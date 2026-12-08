import ast
import math
import operator

import flet as ft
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


class ScientificView(ft.Column):
    def __init__(self):
        super().__init__(visible=False, expand=True, scroll=ft.ScrollMode.AUTO)
        self.expression = ft.TextField(
            label="式", hint_text="sin(π/2)  /  x^2 + 2*y  /  n^2",
            width=640, max_length=100, on_submit=self.evaluate,
        )
        self.variable = ft.Dropdown(
            label="変数", value="x", width=92,
            options=[ft.DropdownOption(name) for name in ("x", "y", "z", "n", "t", "a", "b")],
        )
        self.lower = ft.TextField(label="積分の下限", width=132)
        self.upper = ft.TextField(label="積分の上限", width=132)
        self.first = ft.TextField(label="開始 n", value="1", width=112)
        self.last = ft.TextField(label="終了 n", value="5", width=112)
        self.controls = [
            self.expression,
            ft.Text("三角関数の角度はラジアン。掛け算は * を入力します。"),
            self.keys(("sin", "sin("), ("cos", "cos("), ("tan", "tan("),
                      ("ln", "ln("), ("log₁₀", "log10("), ("√", "sqrt("), ("exp", "exp(")),
            self.keys(*[(symbol, symbol) for symbol in ("x", "y", "z", "n", "t", "a", "b", "π", "e")]),
            self.keys(*[(key, key) for key in "7894561230.()+-*/^"]),
            ft.Row([
                ft.Button("計算", on_click=self.evaluate),
                ft.OutlinedButton("⌫", on_click=lambda _: self.set_expression((self.expression.value or "")[:-1])),
                ft.OutlinedButton("AC", on_click=lambda _: self.set_expression("")),
            ], wrap=True),
            ft.Divider(),
            ft.Row([
                self.variable,
                ft.Button("微分", on_click=lambda _: self.run("微分", "differentiate")),
                ft.Button("積分", on_click=lambda _: self.run("積分", "integrate")),
                self.lower,
                self.upper,
            ], wrap=True),
            ft.Text("上下限を空欄にすると不定積分になります。"),
            ft.Divider(),
            ft.Row([
                self.first,
                self.last,
                ft.Button("数列・和", on_click=self.show_sequence),
            ], wrap=True),
            ft.Text("数列の一般項を n の式で入力します。"),
        ]

    def keys(self, *buttons):
        return ft.Row([
            ft.OutlinedButton(label, on_click=lambda _, text=token: self.append(text))
            for label, token in buttons
        ], wrap=True)

    def append(self, text):
        self.set_expression((self.expression.value or "") + text)

    def set_expression(self, value):
        if len(value) <= 100:
            self.expression.value = value
            self.expression.update()

    def evaluate(self, _):
        self.run("計算結果", "evaluate")

    def run(self, title, operation):
        def result(expression):
            value = calculate(
                operation, expression, self.variable.value,
                self.lower.value or "", self.upper.value or "",
            )
            return [ft.Text(value, size=22, selectable=True)]

        self.show_result(title, result)

    def show_sequence(self, _):
        def result(expression):
            terms, total = sequence(expression, self.first.value or "", self.last.value or "")
            return [ft.Text(f"和 = {total}", size=22, selectable=True)] + [
                ft.Text(f"n = {index}   →   {term}", selectable=True) for index, term in terms
            ]

        self.show_result("数列・和", result)

    def show_result(self, title, render):
        try:
            contents = render(parse_entry(self.expression.value or ""))
        except (ValueError, ArithmeticError, NotImplementedError) as error:
            contents = [ft.Text(str(error), color=ft.Colors.RED_700, selectable=True)]
        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(title),
            content=ft.Column(
                contents, width=450, tight=True, scroll=ft.ScrollMode.AUTO,
            ),
            actions=[ft.TextButton("閉じる", on_click=lambda _: self.page.pop_dialog())],
        ))


class DigitButton(ft.Button):
    def __init__(self, content, on_click, expand=1):
        super().__init__(
            content=content,
            expand=expand,
            bgcolor=ft.Colors.GREY_800,
            color=ft.Colors.WHITE,
            on_click=on_click,
        )


class ActionButton(ft.Button):
    def __init__(self, content, on_click):
        super().__init__(
            content=content,
            expand=1,
            bgcolor=ft.Colors.INDIGO_400,
            color=ft.Colors.WHITE,
            on_click=on_click,
        )


class ExtraActionButton(ft.Button):
    def __init__(self, content, on_click):
        super().__init__(
            content=content,
            expand=1,
            bgcolor=ft.Colors.BLUE_GREY_200,
            color=ft.Colors.BLACK,
            on_click=on_click,
        )


class CalcApp(ft.Container):
    def __init__(self):
        super().__init__()
        self.width = 350
        self.bgcolor = ft.Colors.GREY_900
        self.border_radius = ft.BorderRadius.all(20)
        self.padding = 20
        self.result = ft.Text(value="0", size=24, color=ft.Colors.WHITE)
        self.reset()

        click = self.button_clicked
        self.content = ft.Column(
            controls=[
                ft.Row(controls=[self.result], alignment=ft.MainAxisAlignment.END),
                ft.Row(controls=[
                    ExtraActionButton("AC", click),
                    ExtraActionButton("+/-", click),
                    ExtraActionButton("%", click),
                    ActionButton("/", click),
                ]),
                ft.Row(controls=[
                    DigitButton("7", click),
                    DigitButton("8", click),
                    DigitButton("9", click),
                    ActionButton("*", click),
                ]),
                ft.Row(controls=[
                    DigitButton("4", click),
                    DigitButton("5", click),
                    DigitButton("6", click),
                    ActionButton("-", click),
                ]),
                ft.Row(controls=[
                    DigitButton("1", click),
                    DigitButton("2", click),
                    DigitButton("3", click),
                    ActionButton("+", click),
                ]),
                ft.Row(controls=[
                    DigitButton("0", click, expand=2),
                    DigitButton(".", click),
                    ActionButton("=", click),
                ]),
            ],
        )

    def button_clicked(self, event):
        data = event.control.content

        try:
            if data == "AC":
                self.result.value = "0"
                self.reset()
            elif data == "." or data.isdigit():
                if self.new_operand or self.result.value == "0":
                    self.result.value = "0." if data == "." else data
                elif data != "." or "." not in self.result.value:
                    if len(self.result.value) < 15:
                        self.result.value += data
                self.new_operand = False
            elif self.result.value == "Error":
                return
            elif data in {"+", "-", "*", "/", "="}:
                if data == "=" and self.operator is None:
                    return
                value = float(self.result.value)
                if self.operator is not None and (not self.new_operand or data == "="):
                    value = self.calculate(self.operand1, value, self.operator)
                    self.result.value = self.format_number(value)
                self.operand1 = value
                self.operator = None if data == "=" else data
                self.new_operand = True
            elif data == "%":
                self.result.value = self.format_number(float(self.result.value) / 100)
                self.new_operand = False
            elif data == "+/-":
                self.result.value = self.format_number(-float(self.result.value))
                self.new_operand = False
        except (ArithmeticError, ValueError):
            self.result.value = "Error"
            self.reset()

        self.update()

    def format_number(self, num):
        if not math.isfinite(num):
            raise ValueError("The result is not finite.")
        return "0" if num == 0 else format(num, ".12g")

    def calculate(self, operand1, operand2, operator):
        if operator == "+":
            return operand1 + operand2
        if operator == "-":
            return operand1 - operand2
        if operator == "*":
            return operand1 * operand2
        if operator == "/":
            return operand1 / operand2
        raise ValueError(f"Unknown operator: {operator}")

    def reset(self):
        self.operand1 = 0
        self.operator = None
        self.new_operand = True


def main(page: ft.Page):
    page.title = "電卓"
    page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
    calculator = ft.Column(
        [CalcApp()], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER, expand=True,
    )
    scientific = ScientificView()

    def switch_mode(event):
        calculator.visible = "basic" in event.control.selected
        scientific.visible = not calculator.visible
        page.update()

    page.add(
        ft.SegmentedButton(
            selected=["basic"],
            segments=[
                ft.Segment(value="basic", label=ft.Text("通常電卓")),
                ft.Segment(value="scientific", label=ft.Text("科学計算")),
            ],
            on_change=switch_mode,
        ),
        calculator,
        scientific,
    )


if __name__ == "__main__":
    ft.run(main)
