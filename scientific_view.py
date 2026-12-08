import flet as ft

from scientific import calculate, parse_entry, sequence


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
