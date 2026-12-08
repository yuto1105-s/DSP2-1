import ast
import operator

import flet as ft
import flet.canvas as cv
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


def recurrence(expression, initial, last):
    n, previous = sp.symbols("n a")
    try:
        stop = int(last)
    except ValueError as error:
        raise ValueError("最終添字には整数を入力してください。") from error
    if not 0 <= stop <= 50:
        raise ValueError("最終添字は0〜50にしてください。")
    try:
        polynomial = sp.Poly(expression, previous)
    except sp.PolynomialError as error:
        raise ValueError("a に関して一次の漸化式を入力してください。") from error
    if polynomial.degree() > 1 or previous in initial.free_symbols or n in initial.free_symbols:
        raise ValueError("a に関して一次の漸化式と、a・n を含まない初項を入力してください。")

    slope = polynomial.nth(1)
    offset = polynomial.nth(0)
    values = [initial]
    for index in range(stop):
        value = slope.subs(n, index) * values[-1] + offset.subs(n, index)
        if value.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
            raise ValueError(f"a({index + 1}) が定義されません。")
        if sp.count_ops(value) > 1000:
            raise ValueError("式が複雑すぎます。最終添字を小さくしてください。")
        values.append(value)
    term = sp.Function("a")
    try:
        general = sp.rsolve(term(n + 1) - slope * term(n) - offset, term(n), {term(0): initial})
    except (ValueError, NotImplementedError, sp.PolynomialError):
        general = None
    return general, values


class CalcApp(ft.Container):
    SCIENTIFIC_KEYS = (
        ("sin", "cos", "tan", "ln"),
        ("log10", "sqrt", "exp", "π"),
        ("x", "y", "n", "e"),
        ("(", ")", "^", "a", "⌫"),
        ("dy/dx", "∫ 不定", "∫ 定", "Σ", "漸化式"),
    )
    BASIC_KEYS = (
        ("C / AC", "+/-", "%", "÷"),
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
    OPERATIONS = {
        "dy/dx": ("微分する関数",),
        "∫ 不定": ("被積分関数",),
        "∫ 定": ("上限", "下限", "被積分関数"),
        "Σ": ("終了 n", "開始 n", "一般項（n の式）"),
        "漸化式": ("初項 a(0)", "最終添字", "a(n+1) の式（a は a(n)）"),
    }

    def __init__(self):
        super().__init__(
            width=690, padding=16, bgcolor=ft.Colors.GREY_900,
            border_radius=ft.BorderRadius.all(20),
        )
        self.evaluated = False
        self.operation = None
        self.active_field = 2
        self.selections = [None, None, None]
        self.pending_carets = [None, None, None]
        self.display = ft.TextField(
            border=ft.NoInputBorder(),
            hint_text="0", hint_style=ft.TextStyle(color=ft.Colors.GREY_400),
            color=ft.Colors.WHITE, text_size=30, text_align=ft.TextAlign.RIGHT,
            on_change=self.edited, on_submit=self.enter,
            on_focus=lambda _: self.select_field(2),
            on_selection_change=self.selection_changed,
        )
        self.status = ft.Text("RAD", color=ft.Colors.GREY_400, size=12, selectable=True)
        self.bounds = [
            ft.TextField(
                width=122, height=48, color=ft.Colors.WHITE,
                label_style=ft.TextStyle(color=ft.Colors.GREY_400), dense=True,
                on_focus=lambda _, index=index: self.select_field(index),
                on_submit=self.enter, visible=False,
                on_selection_change=self.selection_changed,
            )
            for index in range(2)
        ]
        self.operation_label = ft.Container()
        self.next_button = ft.TextButton("次へ", on_click=self.advance, visible=False)
        self.fields = [*self.bounds, self.display]
        self.operation_row = ft.Row([
            self.operation_label, ft.Column(self.bounds, spacing=4, tight=True),
            self.next_button,
        ], visible=False)
        rows = []
        for science, basic in zip(self.SCIENTIFIC_KEYS, self.BASIC_KEYS):
            rows.append(ft.Row([
                ft.Row([self.button(key, scientific=True) for key in science], expand=1),
                ft.Row([self.button(key) for key in basic], expand=1),
            ], spacing=16))
        self.content = ft.Column(
            [self.operation_row, self.display, self.status, *rows], horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def button(self, key, scientific=False):
        if key == "C / AC":
            return ft.GestureDetector(
                expand=1,
                mouse_cursor=ft.MouseCursor.CLICK,
                tooltip="1回クリックで1文字削除・ダブルクリックで全消去",
                on_tap=self.delete_character,
                on_double_tap=self.clear_all,
                content=ft.Container(
                    ft.Text(key, color=ft.Colors.BLACK),
                    height=44, alignment=ft.Alignment.CENTER,
                    bgcolor=ft.Colors.BLUE_GREY_200,
                    border_radius=ft.BorderRadius.all(22),
                ),
            )
        background, foreground = ft.Colors.GREY_800, ft.Colors.WHITE
        if scientific:
            background = ft.Colors.BLUE_GREY_800
        elif key in self.OPERATORS or key == "=":
            background = ft.Colors.INDIGO_400
        elif key in {"+/-", "%"}:
            background, foreground = ft.Colors.BLUE_GREY_200, ft.Colors.BLACK
        content = self.operation_text(key) if key.startswith("∫") else key
        return ft.Button(
            content, data=key, expand=2 if key == "0" else 1, height=44,
            bgcolor=background, color=foreground, style=ft.ButtonStyle(padding=0),
            on_click=self.button_clicked,
        )

    @staticmethod
    def operation_text(label, size=14):
        integral = cv.Canvas(
            shapes=[cv.Path([
                cv.Path.MoveTo(11, 3),
                cv.Path.CubicTo(8, 0, 7, 4, 6, 10),
                cv.Path.CubicTo(5, 16, 4, 21, 1, 18),
            ], paint=ft.Paint(color=ft.Colors.WHITE, stroke_width=1.5,
                              style=ft.PaintingStyle.STROKE))],
            width=12, height=20,
        )
        return ft.Row([integral, ft.Text(label[2:], size=size, color=ft.Colors.WHITE)],
                      tight=True, spacing=2)

    def edited(self, _):
        self.evaluated = False
        self.status.value = "RAD"
        self.status.update()

    async def selection_changed(self, event):
        if not event.selection.is_valid:
            return
        index = next(i for i, field in enumerate(self.fields) if field is event.control)
        pending = self.pending_carets[index]
        self.pending_carets[index] = None
        if pending is not None:
            # Reapply the caret after Flutter reports the text update's end position.
            self.selections[index] = (pending, pending)
            if (event.selection.start, event.selection.end) != (pending, pending):
                # Force a selection-only patch even if Python already sent this offset.
                event.control.selection = None
                event.control.update()
                event.control.selection = ft.TextSelection(pending, pending)
                event.control.update()
        else:
            self.selections[index] = (event.selection.start, event.selection.end)

    @staticmethod
    def selection_range(expression, selection):
        if selection is None:
            return len(expression), len(expression)
        # Flutter reports UTF-16 offsets, which can differ from Python indices.
        encoded = expression.encode("utf-16-le")
        return tuple(
            len(encoded[:offset * 2].decode("utf-16-le", errors="ignore"))
            for offset in selection
        )

    def select_field(self, index):
        self.active_field = index
        self.next_button.visible = index < 2
        self.next_button.update()

    async def start_operation(self, operation):
        self.operation = operation
        self.evaluated = False
        labels = self.OPERATIONS[operation]
        self.operation_row.visible = True
        self.operation_label.content = (
            self.operation_text(operation, size=21) if operation.startswith("∫")
            else ft.Text(operation, size=21, color=ft.Colors.WHITE)
        )
        self.display.hint_text = labels[-1]
        self.display.value = ""
        self.selections[:] = [None, None, None]
        self.pending_carets[:] = [None, None, None]
        for index, field in enumerate(self.bounds):
            field.visible = len(labels) == 3
            field.label = labels[index] if field.visible else None
            field.value = ""
            field.selection = None
        self.display.selection = None
        self.active_field = 0 if self.bounds[0].visible else 2
        self.next_button.visible = self.active_field < 2
        self.status.value = "RAD"
        self.update()
        await self.fields[self.active_field].focus()

    async def advance(self, _):
        field = self.fields[self.active_field]
        if not (field.value or "").strip():
            self.status.value = f"{field.label}を入力してください。"
            self.status.update()
            return
        self.select_field(self.active_field + 1)
        self.status.value = "RAD"
        self.status.update()
        await self.fields[self.active_field].focus()

    async def enter(self, event):
        if self.active_field < 2:
            await self.advance(event)
        else:
            self.evaluate()

    def reset_entry(self):
        self.operation = None
        self.active_field = 2
        self.operation_row.visible = False
        self.display.hint_text = "0"
        self.selections[:] = [None, None, None]
        self.pending_carets[:] = [None, None, None]

    async def delete_character(self, _):
        index = self.active_field
        expression = self.fields[index].value or ""
        start, end = self.selection_range(expression, self.selections[index])
        if start == end:
            if start == 0:
                return
            start -= 1
        await self.set_value(index, expression[:start] + expression[end:], start)

    async def clear_all(self, event):
        self.reset_entry()
        for field in self.fields:
            field.value = ""
            field.selection = None
        self.edited(event)
        self.update()
        await self.display.focus()

    async def button_clicked(self, event):
        key = event.control.data
        if key == "=":
            await self.enter(event)
            return
        if key in self.OPERATIONS:
            await self.start_operation(key)
            return
        if key == "⌫":
            await self.delete_character(event)
            return
        index = self.active_field
        field = self.fields[index]
        expression = field.value or ""
        if key in {"+/-", "%"}:
            if start == end:
                start, end = 0, len(expression)
            selected = expression[start:end]
            if key == "+/-":
                token = f"-({selected})" if selected else "-"
            else:
                token = f"({selected})/100" if selected else "0"
        elif key in self.FUNCTION_KEYS:
            function = self.FUNCTION_KEYS[key]
            if fresh_result:
                start = 0
            selected = expression[start:end]
            token = f"{function}({selected})" if selected else f"{function}("
        else:
            if fresh_result and key not in self.OPERATORS:
                start = 0
            token = key
        updated = expression[:start] + token + expression[end:]
        await self.set_value(index, updated, start + len(token))

    async def set_value(self, index, expression, caret):
        if len(expression) > 100:
            self.status.value = "式は100文字までです。"
            self.status.update()
            return

        self.evaluated = False
        field = self.fields[index]
        await field.focus()
        offset = len(expression[:caret].encode("utf-16-le")) // 2
        selection = ft.TextSelection(base_offset=offset, extent_offset=offset)
        self.selections[index] = (offset, offset)
        self.pending_carets[index] = offset if field.value != expression and caret < len(expression) else None
        field.value = expression
        field.selection = selection
        self.status.value = "RAD"
        field.update()
        self.status.update()

    def evaluate(self):
        operation = self.operation
        first, second = [(field.value or "").strip() for field in self.bounds]
        try:
            if operation and self.bounds[0].visible and not (first and second):
                raise ValueError("上の2つの入力欄を埋めてください。")
            expression = parse_entry(self.display.value or ("" if operation else "0"))
            if operation == "Σ":
                terms, total = sequence(expression, second, first)
                self.show_result(f"Σ = {total}", [f"n = {index} → {term}" for index, term in terms])
                result = str(total)
            elif operation == "漸化式":
                general, terms = recurrence(expression, parse_entry(first), second)
                formula = f"a(n) = {general}" if general is not None else "一般項を求められませんでした。"
                self.show_result(formula, [f"a({index}) = {term}" for index, term in enumerate(terms)])
                return
            elif operation == "dy/dx":
                result = calculate("differentiate", expression)
            elif operation in {"∫ 不定", "∫ 定"}:
                result = calculate("integrate", expression, "x", second, first) if operation == "∫ 定" else calculate("integrate", expression)
            else:
                result = calculate("evaluate", expression)
        except (ValueError, ArithmeticError, NotImplementedError) as error:
            self.status.value = str(error)
            self.status.update()
            return
        if len(result) > 100:
            self.show_result("計算結果", [result])
            return
        self.reset_entry()
        self.display.value = result
        offset = len(result.encode("utf-16-le")) // 2
        self.display.selection = ft.TextSelection(base_offset=offset, extent_offset=offset)
        self.selections[2] = (offset, offset)
        self.status.value = "RAD"
        self.evaluated = True
        self.update()

    def show_result(self, title, lines):
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(title, selectable=True),
            actions=[ft.TextButton("閉じる", on_click=lambda _: self.page.pop_dialog())],
            content=ft.Column(
                [ft.Text(line, selectable=True) for line in lines],
                width=390, tight=True, scroll=ft.ScrollMode.AUTO,
            ),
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
