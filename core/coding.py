"""Test-driven, single-argument arithmetic functions. No execution of source text."""

import ast
import json
import keyword
import re
from fractions import Fraction

NUMBER = r"-?\d{1,9}(?:\.\d{1,6})?"
CASE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9_]{0,30})\(\s*("
    + NUMBER
    + r")\s*\)\s*(?:==|→|->)\s*("
    + NUMBER
    + r")(?![\d.eE])"
)


def requested(query):
    return bool(
        re.search(r"\b(?:write|build|implement|create|make)\b", query, re.I)
        and re.search(r"\bpython\b", query, re.I)
        and CASE.search(query)
    )


def examples(body):
    rows = CASE.findall(body)
    if not 1 <= len(rows) <= 12 or len({r[0] for r in rows}) != 1 or keyword.iskeyword(rows[0][0]):
        raise ValueError("Supply 1–12 numeric examples for one Python function.")
    return rows


def check(code, rows):
    """Interpret a tiny expression tree with exact fractions, no exec, eval or imports."""
    tree = ast.parse(code)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise ValueError("Expected one function.")
    fn = tree.body[0]
    if (
        fn.name != rows[0][0]
        or fn.decorator_list
        or fn.returns
        or getattr(fn, "type_params", None)
        or ast.unparse(fn.args) != "x"
        or len(fn.body) != 1
        or not isinstance(fn.body[0], ast.Return)
        or len(list(ast.walk(fn))) > 42
    ):
        raise ValueError("Use def " + rows[0][0] + "(x) and a single return expression.")

    def visit(n, x):
        if isinstance(n, ast.Name) and n.id == "x":
            return x
        if (
            isinstance(n, ast.Constant)
            and type(n.value) in (int, float)
            and re.fullmatch(NUMBER, str(n.value))
        ):
            return Fraction(str(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -visit(n.operand, x)
        if isinstance(n, ast.BinOp):
            a, b = visit(n.left, x), visit(n.right, x)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
        raise ValueError("Use x, numeric constants and + - * / only.")

    for name, x, expected in rows:
        if visit(fn.body[0].value, Fraction(x)) != Fraction(expected):
            raise ValueError("Failed example " + name + "(" + x + ") == " + expected)
    return ast.unparse(fn)


def step(name, body, inputs, model, stop):
    if name == "contract":
        return "def " + examples(body)[0][0] + "(x) with a single arithmetic return expression"
    if name == "compose":
        signature = inputs["contract"].split(" with ")[0]
        return signature + ":\n    return " + formula(body)
    if name == "examples":
        return json.dumps(examples(body))
    if name in ("implement", "repair"):
        context = body[:400] + "\n" + inputs["contract"]
        if name == "repair":
            context += "\nFix: " + inputs["evaluate"][:90] + "\nDraft: " + inputs["implement"][:95]
        response = model.generate(
            "Output only Python code. Use x and + - * / with numeric constants. No imports or comments.",
            context,
            128,
            stop,
        )
        fence = chr(96) * 3
        snippet = re.search(fence + r"(?:python|py)?\s*(.*?)" + fence, response, re.S)
        return (snippet[1] if snippet else response).strip()
    data = json.loads(inputs["examples"])
    try:
        code = check(inputs.get("compose", inputs.get("implement", inputs.get("repair"))), data)
    except (ValueError, TypeError, SyntaxError, ArithmeticError, RecursionError) as exc:
        if name == "check_formula":
            raise ValueError(
                "The arithmetic instruction and examples do not agree. Check both."
            ) from None
        if name == "retest":
            raise ValueError(
                "The revision failed the arithmetic contract. No verified function was produced."
            ) from None
        return "Rejected · " + (
            str(exc) if type(exc) == ValueError else "Invalid syntax or arithmetic."
        )
    fence = chr(96) * 3
    return (
        f"{len(data)} supplied examples passed with rational arithmetic. Unseen inputs are unverified.\n\n"
        + fence
        + "python\n"
        + code
        + "\n"
        + fence
    )


def formula(body):
    """Compile only explicit unary transformations. Never guess a rule from samples."""
    prefix = body[: CASE.search(body).start()].lower()
    action = re.fullmatch(
        r"(?:(?:could|can|would) you |please )*(?:write|build|create|make|implement) "
        r"(?:a )?python(?: function)? (?:to |that )?(.+?)(?:[. ,:\n]+(?:tests?|examples?)?)?[. ,:\n]*",
        prefix,
    )
    if not action:
        return None
    expressions = {
        "double": "x * 2",
        "triple": "x * 3",
        "halve": "x / 2",
        "negate": "-x",
        "square": "x * x",
        "cube": "x * x * x",
    }
    expression = "x"
    parts = re.split(r"\s+(?:and then|then|and)\s+", action[1])
    if len(parts) > 4:
        return None
    for part in parts:
        verb = re.fullmatch(
            r"(double|triple|halve|negate|square|cube)s?(?: a number| the input| x| it)?", part
        )
        arg = re.fullmatch(
            r"(add|subtract|multiply|divide)(?: a number| the input| x| it)?(?: by)? ("
            + NUMBER
            + r")(?: to x| from x)?",
            part,
        )
        if verb:
            expr = expressions[verb[1]]
        elif arg:
            op = {"add": "+", "subtract": "-", "multiply": "*", "divide": "/"}[arg[1]]
            expr = "x " + op + " " + arg[2]
        else:
            return None
        expression = expr.replace("x", "(" + expression + ")")
    return expression
