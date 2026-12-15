"""Conservative lexical matching of simple module-level call sites.

No submitted imports, expressions or function bodies are executed. Runtime
bindings can differ (e.g. monkeypatches, import hooks and side effects).
"""
import ast
import code_review

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

def _module(path):
    return (path[:-12] if path.endswith("/__init__.py") else path[:-3]).replace("/", ".")

def _base(path, statement):
    if not statement.level:
        return statement.module or ""
    package = _module(path) if path.endswith("/__init__.py") else _module(path).rpartition(".")[0]
    parts = package.split(".") if package else []
    if statement.level > len(parts):
        return None
    return ".".join(parts[:len(parts)-statement.level+1] +
                    ([statement.module] if statement.module else []))

# Only inspect expressions evaluated at module level. Avoid lazy/conditional
# contexts, scopes, and assignment expressions that alter bindings mid-expression.
_EAGER = (ast.Call, ast.BinOp, ast.UnaryOp, ast.List, ast.Tuple, ast.Set,
          ast.Dict, ast.Attribute, ast.Subscript, ast.Slice, ast.Starred,
          ast.keyword, ast.JoinedStr, ast.FormattedValue)

def _expression_calls(stmt):
    if not isinstance(stmt, (ast.Expr, ast.Assign, ast.AnnAssign)):
        return
    root = stmt.value
    if root is None or any(isinstance(n, ast.NamedExpr) for n in ast.walk(root)):
        return
    # Child-first traversal exposes calls nested in arguments and ordinary
    # expressions. This is lexical evidence, not simulated evaluation order.
    def walk(node):
        if not isinstance(node, _EAGER):
            return
        for child in ast.iter_child_nodes(node):
            yield from walk(child)
        if isinstance(node, ast.Call):
            yield node
    yield from walk(root)

def _alias(value, bindings):
    # Copy only an explicit known lexical reference, never evaluate a value.
    if isinstance(value, ast.Name):
        return bindings.get(value.id)
    if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
        base = bindings.get(value.value.id)
        if base and base[0] == "module":
            return ("imported", base[1], value.attr)
    return None

def _updates(path, tree, modules, visit):
    """Track explicit lexical bindings in statement order, clearing on unknown constructs."""
    bindings = {}
    for stmt in tree.body:
        for call in _expression_calls(stmt):
            visit(call, bindings)
        if isinstance(stmt, FUNCTIONS):
            bindings.pop(stmt.name, None)
            if not stmt.decorator_list and not stmt.name.startswith("_"):
                bindings[stmt.name] = ("function", path, stmt.name, stmt.lineno)
        elif isinstance(stmt, ast.ClassDef):
            bindings.pop(stmt.name, None)
        elif isinstance(stmt, ast.Import):
            for name in stmt.names:
                local = name.asname or name.name.split(".")[0]
                bindings.pop(local, None)
                if name.name in modules and (name.asname or "." not in name.name):
                    bindings[local] = ("module", modules[name.name])
        elif isinstance(stmt, ast.ImportFrom):
            base = _base(path, stmt)
            for name in stmt.names:
                if name.name == "*":
                    bindings.clear()
                    continue
                local = name.asname or name.name
                bindings.pop(local, None)
                if base in modules:
                    bindings[local] = ("imported", modules[base], name.name)
        elif isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            # A bare annotation of a module variable does not rebind it.
            if isinstance(stmt, ast.AnnAssign) and stmt.value is None and isinstance(stmt.target, ast.Name):
                if any(isinstance(n, ast.NamedExpr) for n in ast.walk(stmt.annotation)):
                    bindings.clear()
                continue
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            if all(isinstance(t, ast.Name) for t in targets):
                # RHS is evaluated before all simple assignment targets.
                source = _alias(stmt.value, bindings)
                for t in targets:
                    bindings.pop(t.id, None)
                    if source is not None:
                        bindings[t.id] = source
            else:
                bindings.clear()
        elif isinstance(stmt, (ast.Pass, ast.Expr)):
            # Unknown expressions could mutate runtime state; this model is
            # lexical only. Explicit walrus writes invalidate the local names.
            for node in ast.walk(stmt):
                if isinstance(node, ast.NamedExpr):
                    bindings.pop(node.target.id, None)
        else:
            # Conditional statements, deletes, loops, etc. are not resolved.
            bindings.clear()
        if any(isinstance(n, ast.NamedExpr) for n in ast.walk(stmt)) and not isinstance(stmt, FUNCTIONS):
            bindings.clear()
    return bindings

def _literal_positional(node):
    """Count a list/tuple display, recursively handling only literal expansions."""
    if not isinstance(node, (ast.List, ast.Tuple)):
        return None
    size = 0
    for item in node.elts:
        n = _literal_positional(item.value) if isinstance(item, ast.Starred) else 1
        if n is None:
            return None
        size += n
    return size


def _literal_keywords(node):
    """Resolve a dict display's keys without evaluating any value expressions."""
    if not isinstance(node, ast.Dict):
        return None
    keys = set()
    for key, value in zip(node.keys, node.values):
        if key is None:
            nested = _literal_keywords(value)
            if nested is None:
                return None
            keys.update(nested)
        elif isinstance(key, ast.Constant) and type(key.value) is str:
            keys.add(key.value)
        else:
            return None
    # Duplicate keys within a literal dictionary are overwritten by Python.
    return keys


def call_shape(call):
    """Count statically knowable argument shapes; unknown or invalid -> None.

    Duplicate keywords across separate call arguments are invalid, unlike
    duplicates inside a dictionary display. The existing bounded AST supplies
    the size/depth limit. This predicts binding only, not value evaluation.
    """
    n = 0
    for arg in call.args:
        size = _literal_positional(arg.value) if isinstance(arg, ast.Starred) else 1
        if size is None:
            return None
        n += size
    keys = set()
    for kw in call.keywords:
        part = {kw.arg} if kw.arg is not None else _literal_keywords(kw.value)
        if part is None or keys & part:
            return None
        keys.update(part)
    return n, sorted(keys)


def collect(project, valid, public):
    modules = {_module(p): p for p in valid}
    trees = {p: code_review.bounded_tree(project["files"][p]) for p in sorted(valid)}
    # Separate direct declarations from explicit re-exports. Do not infer
    # arbitrary module attributes or overwritten public declarations.
    exports = {}
    forwards = {}
    for path, tree in trees.items():
        final = _updates(path, tree, modules, lambda call, bindings: None)
        counts = {}
        for name, line, shape in public[path]:
            counts[name] = counts.get(name, 0) + 1
        exports[path] = {name: binding for name, binding in final.items()
                         if binding[0] == "function" and binding[2] == name and counts.get(name) == 1}
        forwards[path] = {name: binding[1:] for name, binding in final.items()
                          if binding[0] == "imported" and not name.startswith("_") and name not in counts}
    def resolve(path, name):
        # Follow only explicit final lexical import references. A bounded
        # chain must end at a unique direct function, not another unknown.
        visited=set()
        for _ in range(7):  # six forwarding edges plus the direct target
            key=(path,name)
            if key in visited:
                return None
            visited.add(key)
            target=exports.get(path,{}).get(name)
            if target is not None:
                return target
            next_key=forwards.get(path,{}).get(name)
            if next_key is None:
                return None
            path,name=next_key
        return None
    rows = {}
    skipped = 0
    for path, tree in trees.items():
        def visit(call, bindings):
            nonlocal skipped
            targets = None
            if isinstance(call.func, ast.Name):
                binding = bindings.get(call.func.id)
                if binding and binding[0] == "function":
                    targets = binding
                elif binding and binding[0] == "imported":
                    targets = resolve(binding[1], binding[2])
            elif isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
                binding = bindings.get(call.func.value.id)
                if binding and binding[0] == "module":
                    targets = resolve(binding[1], call.func.attr)
            shape = call_shape(call) if targets else None
            if shape is None:
                skipped += 1
                return
            n, keys = shape
            _, target, name, line = targets
            if exports.get(target, {}).get(name) != targets:
                skipped += 1
                return
            # Exact declaration line and structural call AST, for cross-version matching.
            rows[path, call.lineno, call.col_offset] = (target, name, line, n,
                keys, ast.dump(call, include_attributes=False))
        _updates(path, tree, modules, visit)
    return rows, skipped
