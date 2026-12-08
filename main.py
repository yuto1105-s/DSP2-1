import ast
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


class CalcApp(ft.Container):
    SCIENTIFIC_KEYS = (
        ("sin", "cos", "tan", "ln"),
        ("log10", "sqrt", "exp", "π"),
        ("x", "y", "n", "e"),
        ("(", ")", "^", "⌫"),
        ("微分", "積分", "数列", "z"),
    )
    BASIC_KEYS = (
        ("AC", "+/-", "%", "÷"),
        ("7", "8", "9", "×"),
        ("4", "5", "6", "-"),
        ("1", "2", "3", "+"),
        ("0", ".", "="),
    )
    FUNCTION_KEYS = {
        "sin": "sin", "cos": "cos", "tan": "tan", "ln": "ln",
        "log10": "log10", "sqrt": "sqrt", "exp": "exp",
    }
    OPERATORS = {"+", "-", "×", "÷", "^"}

    def __init__(self):
        super().__init__(
            width=690, padding=16, bgcolor=ft.Colors.GREY_900,
            border_radius=ft.BorderRadius.all(20),
        )
        self.evaluated = False
        self.display = ft.TextField(
            border=ft.InputBorder.NONE,
            hint_text="0", hint_style=ft.TextStyle(color=ft.Colors.GREY_400),
            color=ft.Colors.WHITE, text_size=30, text_align=ft.TextAlign.RIGHT,
            on_change=self.edited, on_submit=self.evaluate,
        )
        self.status = ft.Text("RAD", color=ft.Colors.GREY_400, size=12, selectable=True)
        rows = []
        for science, basic in zip(self.SCIENTIFIC_KEYS, self.BASIC_KEYS):
            rows.append(ft.Row([
                ft.Row([self.button(key, scientific=True) for key in science], expand=1),
                ft.Row([self.button(key) for key in basic], expand=1),
            ], spacing=16))
        self.content = ft.Column(
            [self.display, self.status, *rows], horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def button(self, key, scientific=False):
        background, foreground = ft.Colors.GREY_800, ft.Colors.WHITE
        if scientific:
            background = ft.Colors.BLUE_GREY_800
        elif key in self.OPERATORS or key == "=":
            background = ft.Colors.INDIGO_400
        elif key in {"AC", "+/-", "%"}:
            background, foreground = ft.Colors.BLUE_GREY_200, ft.Colors.BLACK
        return ft.Button(
            key, expand=2 if key == "0" else 1, height=44,
            bgcolor=background, color=foreground, style=ft.ButtonStyle(padding=0),
            on_click=self.button_clicked,
        )

    def edited(self, _):
        self.evaluated = False
        self.status.value = "RAD"
        self.status.update()

    def button_clicked(self, event):
        key = event.control.content
        expression = self.display.value or ""
        if key == "=":
            self.evaluate(event)
            return
        if key in {"微分", "積分", "数列"}:
            self.show_options(key, expression)
            return
        if key == "AC":
            expression = ""
        elif key == "⌫":
            expression = expression[:-1]
        elif key == "+/-":
            expression = f"-({expression})" if expression else "-"
        elif key == "%":
            expression = f"({expression})/100" if expression else "0"
        elif key in self.FUNCTION_KEYS:
            function = self.FUNCTION_KEYS[key]
            expression = f"{function}({expression})" if self.evaluated else f"{expression}{function}("
        else:
            if self.evaluated and key not in self.OPERATORS:
                expression = ""
            expression += key
        self.set_display(expression)

    def set_display(self, expression):
        self.evaluated = False
        if len(expression) > 100:
            self.status.value = "式は100文字までです。"
        else:
            self.display.value = expression
            self.status.value = "RAD"
            self.display.update()
        self.status.update()

    def evaluate(self, _):
        try:
            result = calculate("evaluate", parse_entry(self.display.value or "0"))
        except (ValueError, ArithmeticError) as error:
            self.status.value = str(error)
            self.status.update()
            return
        if len(result) > 100:
            self.show_dialog("計算結果", [ft.Text(result, selectable=True)])
            return
        self.set_display(result)
        self.evaluated = True

    def show_options(self, operation, expression):
        variable = ft.Dropdown(
            label="変数", value="x", width=100,
            options=[ft.DropdownOption(name) for name in ("x", "y", "z", "n", "t", "a", "b")],
        )
        lower = ft.TextField(label="下限", width=120)
        upper = ft.TextField(label="上限", width=120)
        if operation == "数列":
            lower.label, lower.value = "開始 n", "1"
            upper.label, upper.value = "終了 n", "5"
            fields = [ft.Text("一般項の変数には n を使います。"), ft.Row([lower, upper])]
        elif operation == "積分":
            fields = [ft.Row([variable, lower, upper]), ft.Text("上下限を空欄にすると不定積分になります。")]
        else:
            fields = [variable]

        def calculate_result(_):
            try:
                parsed = parse_entry(expression or "0")
                if operation == "数列":
                    terms, total = sequence(parsed, lower.value or "", upper.value or "")
                    result = f"和 = {total}\n" + "\n".join(f"n = {index}   →   {term}" for index, term in terms)
                else:
                    kind = "integrate" if operation == "積分" else "differentiate"
                    result = calculate(kind, parsed, variable.value, lower.value or "", upper.value or "")
            except (ValueError, ArithmeticError, NotImplementedError) as error:
                result = str(error)
            self.page.pop_dialog()
            self.show_dialog(operation, [ft.Text(result, size=18, selectable=True)])

        self.show_dialog(operation, [ft.Text(expression or "0", selectable=True), *fields], calculate_result)

    def show_dialog(self, title, controls, calculate_result=None):
        actions = [ft.TextButton("閉じる", on_click=lambda _: self.page.pop_dialog())]
        if calculate_result is not None:
            actions.append(ft.Button("計算", on_click=calculate_result))
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(title), actions=actions,
            content=ft.Column(controls, width=390, tight=True, scroll=ft.ScrollMode.AUTO),
        ))


def main(page: ft.Page):
    page.title = "電卓"
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.add(ft.Row(
        [CalcApp()], alignment=ft.MainAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
    ))


if __name__ == "__main__":
    ft.run(main)
