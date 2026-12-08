import ast
import operator
from dataclasses import dataclass

import numpy as np
import sympy as sp
from sympy.matrices.exceptions import MatrixError, NonInvertibleMatrixError


OPERATIONS = (
    ("A + B", True), ("A × B", True), ("Aᵀ", False),
    ("det(A)", False), ("A⁻¹", False), ("Ax = b", True),
    ("行簡約 (RREF)", False), ("rank(A)", False),
    ("内積 A · B", True), ("ノルム ‖A‖", False),
    ("固有値・固有ベクトル", False),
)

CONSTANTS = {"π": sp.pi, "pi": sp.pi, "e": sp.E, "i": sp.I, "I": sp.I}
BINARY_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def parse_entry(source):
    """Convert arithmetic expressions without executing Python code."""
    source = source.strip().translate(str.maketrans("−×÷＾", "-*/^"))
    if not source:
        return sp.S.Zero
    if len(source) > 100:
        raise ValueError("1マスは100文字までです。")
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
            if node.func.id == "sqrt" and len(node.args) == 1 and not node.keywords:
                return sp.sqrt(convert(node.args[0]))
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Pow):
                if right.is_Rational is not True or abs(right) > 100:
                    raise ValueError("べき乗の指数には −100〜100 の有理数を使ってください。")
                return left ** right
            calculate = BINARY_OPERATORS.get(type(node.op))
            if calculate:
                return calculate(left, right)
        raise ValueError("数値、文字、四則演算、べき乗、sqrt(式) が使えます。")

    # Restrict syntactic depth and chained powers before constructing exact numbers.
    nodes = list(ast.walk(tree))
    if len(nodes) > 65 or sum(isinstance(node, ast.Pow) for node in nodes) > 2:
        raise ValueError("式が複雑すぎます。")
    value = convert(tree.body)
    if value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ValueError("0での除算など、定義されない値です。")
    return value


@dataclass
class Result:
    entries: list
    note: str = ""


def row_reduction(matrix):
    reduced = matrix.copy()
    operations = []
    pivot_row = 0
    for column in range(reduced.cols):
        pivot = next(
            (row for row in range(pivot_row, reduced.rows)
             if sp.simplify(reduced[row, column]).is_zero is not True),
            None,
        )
        if pivot is None:
            continue
        if pivot != pivot_row:
            reduced.row_swap(pivot, pivot_row)
            operations.append((f"R{pivot_row + 1} ↔ R{pivot + 1}", reduced.copy()))
        divisor = sp.simplify(reduced[pivot_row, column])
        if divisor != 1:
            reduced.row_op(pivot_row, lambda value, _: sp.cancel(value / divisor))
            operations.append((f"R{pivot_row + 1} ÷ ({divisor})", reduced.copy()))
        for row in range(reduced.rows):
            factor = sp.simplify(reduced[row, column])
            if row != pivot_row and factor.is_zero is not True:
                reduced.row_op(
                    row, lambda value, col: sp.cancel(value - factor * reduced[pivot_row, col])
                )
                operations.append((f"R{row + 1} − ({factor}) · R{pivot_row + 1}", reduced.copy()))
        pivot_row += 1
        if pivot_row == reduced.rows:
            break
    return reduced, operations


def eigenvectors(matrix):
    if matrix.rows <= 4 or matrix.free_symbols:
        try:
            entries = []
            for value, multiplicity, vectors in matrix.eigenvects():
                entries.append((f"固有値 {value}（代数的重複度 {multiplicity}）", ""))
                entries.extend((f"基底ベクトル {index}", v) for index, v in enumerate(vectors, 1))
            if entries:
                return Result(entries)
        except (NotImplementedError, MatrixError, sp.PolynomialError):
            pass
    if matrix.free_symbols:
        raise ValueError("この文字式の固有ベクトルを求められません。文字に値を代入して試してください。")
    values, vectors = np.linalg.eig(np.array(matrix.tolist(), dtype=complex))
    return Result([
        (f"λ{index + 1} ≈ {value:.9g}", sp.Matrix(vectors[:, index].tolist()))
        for index, value in enumerate(values)
    ], "数値近似です。重複固有値の固有空間の基底は、低次の厳密計算で確認してください。")


def calculate(operation, a, b=None):
    if operation == "A + B" and a.shape != b.shape:
        raise ValueError("加算では A と B を同じサイズにしてください。")
    if operation == "A × B" and a.cols != b.rows:
        raise ValueError("A の列数と B の行数を同じにしてください。")
    if operation in {"det(A)", "A⁻¹", "固有値・固有ベクトル"} and not a.is_square:
        raise ValueError("A を正方行列にしてください。")
    if operation == "Ax = b":
        if b.shape != (a.rows, 1):
            raise ValueError("右辺 b には、A と同じ行数で1列の B を入力してください。")
        try:
            solution, parameters = a.gauss_jordan_solve(b)
        except ValueError:
            return Result([("解なし", "方程式を満たす解はありません。")])
        if not parameters.rows:
            return Result([("一意の解", solution)])
        return Result([("解は無数にあります", solution)], f"自由パラメータ {', '.join(map(str, parameters))}")
    if operation == "行簡約 (RREF)":
        reduced, steps = row_reduction(a)
        return Result([("簡約結果", reduced)] + steps)
    if operation == "固有値・固有ベクトル":
        return eigenvectors(a)
    if operation == "A⁻¹":
        try:
            return Result([(operation, a.inv())])
        except NonInvertibleMatrixError as error:
            raise ValueError("行列式が0のため、逆行列は存在しません。") from error
    if operation in {"内積 A · B", "ノルム ‖A‖"}:
        if min(a.shape) != 1 or (b is not None and min(b.shape) != 1):
            raise ValueError("ベクトルには1行または1列の行列を入力してください。")
        if b is not None and len(a) != len(b):
            raise ValueError("A と B の成分数を同じにしてください。")
        squared = sum(value * sp.conjugate(value) for value in a)
        value = sp.sqrt(squared) if b is None else sum(sp.conjugate(x) * y for x, y in zip(a, b))
        return Result([(operation, sp.simplify(value))])

    actions = {
        "A + B": lambda: a + b, "A × B": lambda: a * b,
        "Aᵀ": lambda: a.T, "det(A)": a.det, "rank(A)": a.rank,
    }
    return Result([(operation, actions[operation]())])
