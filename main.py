import math

import flet as ft

from matrix_view import LinearAlgebraView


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
    page.fonts = {"Calculator Japanese": "fonts/CalculatorJapanese.otf"}
    page.theme = ft.Theme(font_family="Calculator Japanese")
    page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
    calculator = ft.Column(
        [CalcApp()], horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER, expand=True,
    )
    linear_algebra = LinearAlgebraView()

    def switch_mode(event):
        calculator.visible = "basic" in event.control.selected
        linear_algebra.visible = not calculator.visible
        page.update()

    page.add(
        ft.SegmentedButton(
            selected=["basic"],
            segments=[
                ft.Segment(value="basic", label=ft.Text("通常電卓")),
                ft.Segment(value="linear", label=ft.Text("線形代数")),
            ],
            on_change=switch_mode,
        ),
        calculator,
        linear_algebra,
    )


if __name__ == "__main__":
    ft.run(main, no_cdn=True)
