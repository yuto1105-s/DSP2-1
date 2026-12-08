import ast
import operator

import sympy as sp


FUNCTIONS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
    "ln": sp.log, "log": sp.log, "log10": lambda value: sp.log(value, 10),
    "sqrt": sp.sqrt, "exp": sp.exp,
}
CONSTANTS = {"π": sp.pi, "pi": sp.pi, "e": sp.E, "i": sp.I, "I": sp.I}
BINARY_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def parse_entry(source):
    """Convert arithmetic expressions without executing Python code."""
    source = source.strip().translate(str.maketrans("−×÷＾", "-*/^"))
    if not source:
        raise ValueError("式を入力してください。")
    if len(source) > 100:
        raise ValueError("式は100文字までです。")
    source = source.replace("^", "**")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as error:
        raise ValueError("式を確認してください。掛け算には * を付けます。") from error

    def convert(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(source, node)
            if abs(node.value) > 10**100:
                raise ValueError("数値が大きすぎます。")
            if "e" in literal.lower() and abs(int(literal.lower().split("e")[1].replace("_", ""))) > 100:
                raise ValueError("科学表記の指数は −100〜100 にしてください。")
            return sp.Rational(literal.replace("_", ""))
        if isinstance(node, ast.Name):
            return CONSTANTS.get(node.id, sp.Symbol(node.id))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = convert(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = FUNCTIONS.get(node.func.id)
            if function is not None and len(node.args) == 1 and not node.keywords:
                return function(convert(node.args[0]))
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Pow):
                if right.is_Rational is not True or abs(right) > 100:
                    raise ValueError("べき乗の指数には −100〜100 の有理数を使ってください。")
                return left ** right
            calculate = BINARY_OPERATORS.get(type(node.op))
            if calculate:
                return calculate(left, right)
        raise ValueError("使える演算子や関数を確認してください。")

    # Restrict syntactic depth and chained powers before constructing exact numbers.
    nodes = list(ast.walk(tree))
    if len(nodes) > 65 or sum(isinstance(node, ast.Pow) for node in nodes) > 2:
        raise ValueError("式が複雑すぎます。")
    value = convert(tree.body)
    if value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ValueError("0での除算など、定義されない値です。")
    return value



def calculate(operation, expression, variable="x", lower="", upper=""):
    symbol = sp.Symbol(variable)
    if operation == "evaluate":
        result = expression
    elif operation == "differentiate":
        result = sp.diff(expression, symbol)
    elif operation == "integrate":
        lower, upper = lower.strip(), upper.strip()
        if bool(lower) != bool(upper):
            raise ValueError("定積分には下限と上限の両方が必要です。")
        if not lower:
            result = sp.integrate(expression, symbol)
            if result.has(sp.Integral):
                raise ValueError("この式の不定積分を求められませんでした。")
            return f"{result} + C"
        start, stop = parse_entry(lower), parse_entry(upper)
        if symbol in (start.free_symbols | stop.free_symbols):
            raise ValueError("積分の変数を上下限に含めることはできません。")
        result = sp.integrate(expression, (symbol, start, stop))
        if result.has(sp.Integral):
            raise ValueError("この式の定積分を求められませんでした。")
    else:
        raise ValueError("演算を選択してください。")

    if result.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise ValueError("有限の結果が得られませんでした。")
    return str(result)


def sequence(expression, lower, upper):
    try:
        start, stop = int(lower), int(upper)
    except ValueError as error:
        raise ValueError("数列の開始と終了に整数を入力してください。") from error
    if not -10000 <= start <= stop <= 10000 or stop - start >= 100:
        raise ValueError("開始と終了は −10000〜10000、項数は100以下にしてください。")
    symbol = sp.Symbol("n")
    terms = [expression.subs(symbol, index) for index in range(start, stop + 1)]
    if any(term.has(sp.oo, -sp.oo, sp.zoo, sp.nan) for term in terms):
        raise ValueError("指定範囲に定義されない項があります。")
    return [(index, term) for index, term in zip(range(start, stop + 1), terms)], sp.Add(*terms)
