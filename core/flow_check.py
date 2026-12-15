"""Conservative intraprocedural local-binding analysis; no source execution.

Only simple statement suites are analyzed. Unsupported scopes/syntax abstain.
Findings describe syntactic paths, not a proof of feasible control flow.
"""
import ast

STATEMENTS=(ast.Assign,ast.AnnAssign,ast.AugAssign,ast.Expr,ast.Return,
            ast.Raise,ast.If,ast.Pass,ast.Assert)
SCOPE_COMPLEX=(ast.Lambda,ast.NamedExpr,ast.ListComp,ast.SetComp,ast.DictComp,
               ast.GeneratorExp,ast.Yield,ast.YieldFrom,ast.Await)
DYNAMIC={"exec","eval","locals","globals","vars"}

def names(target):
    if isinstance(target,ast.Name):
        return {target.id}
    if isinstance(target,(ast.Tuple,ast.List)):
        result=set()
        for item in target.elts:
            result.update(names(item))
        return result
    if isinstance(target,ast.Starred):
        return names(target.value)
    raise ValueError("Unsupported assignment target.")

def eligibility(function):
    bound=set()
    def visit(suite):
        for s in suite:
            if not isinstance(s,STATEMENTS):
                raise ValueError("Unsupported statement.")
            if isinstance(s,ast.If):
                visit(s.body);visit(s.orelse)
                exprs=[s.test]
            else:
                # A local annotation alone creates a binding slot but is
                # not an assignment; its expression is not evaluated here.
                if isinstance(s,ast.Assign):
                    for t in s.targets:bound.update(names(t))
                    exprs=[s.value]
                elif isinstance(s,(ast.AnnAssign,ast.AugAssign)):
                    bound.update(names(s.target))
                    exprs=[s.value]
                else:
                    exprs=list(ast.iter_child_nodes(s))
            for expr in exprs:
                if expr is None:continue
                for n in ast.walk(expr):
                    if isinstance(n,SCOPE_COMPLEX) or (isinstance(n,ast.Name) and n.id in DYNAMIC):
                        raise ValueError("Unsupported expression scope.")
    visit(function.body)
    return bound

def analyze(function,add):
    try:
        bound=eligibility(function)
    except ValueError:
        return
    a=function.args
    params={p.arg for p in [*a.posonlyargs,*a.args,*a.kwonlyargs,a.vararg,a.kwarg] if p}
    locals_=bound|params

    def read(node,must,may):
        if node is None:return
        if isinstance(node,ast.Name):
            if isinstance(node.ctx,ast.Load):
                check(node,must,may)
            return
        if isinstance(node,ast.BoolOp):
            for value in node.values:
                read(value,must,may)
                if isinstance(value,ast.Constant) and (
                    isinstance(node.op,ast.And) and not bool(value.value) or
                    isinstance(node.op,ast.Or) and bool(value.value)
                ):break
            return
        if isinstance(node,ast.IfExp):
            read(node.test,must,may)
            if isinstance(node.test,ast.Constant):
                read(node.body if bool(node.test.value) else node.orelse,must,may)
            else:
                read(node.body,must,may);read(node.orelse,must,may)
            return
        for child in ast.iter_child_nodes(node):read(child,must,may)

    def check(node,must,may):
        if node.id in locals_ and node.id not in must:
            add("local_before_assignment" if node.id not in may else "local_maybe_unassigned",node)

    def suite(statements,must,may):
        must=set(must);may=set(may)
        for s in statements:
            if isinstance(s,ast.If):
                read(s.test,must,may)
                if isinstance(s.test,ast.Constant):
                    paths=[suite(s.body if bool(s.test.value) else s.orelse,must,may)]
                else:
                    paths=[suite(s.body,must,may),suite(s.orelse,must,may)]
                paths=[p for p in paths if p is not None]
                if not paths:return None
                must=set.intersection(*(p[0] for p in paths))
                may=set.union(*(p[1] for p in paths))
            elif isinstance(s,ast.Assign):
                read(s.value,must,may)
                for t in s.targets:
                    new=names(t);must.update(new);may.update(new)
            elif isinstance(s,ast.AnnAssign):
                read(s.value,must,may)
                if s.value is not None:
                    new=names(s.target);must.update(new);may.update(new)
            elif isinstance(s,ast.AugAssign):
                check(s.target,must,may)
                read(s.value,must,may)
                new=names(s.target);must.update(new);may.update(new)
            elif isinstance(s,(ast.Return,ast.Raise)):
                for child in ast.iter_child_nodes(s):read(child,must,may)
                return None
            else:
                for child in ast.iter_child_nodes(s):read(child,must,may)
        return must,may

    suite(function.body,params,params)
