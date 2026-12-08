import csv
import io

import flet as ft
import numpy as np
import sympy as sp
from sympy.matrices.exceptions import MatrixError

from linear_algebra import OPERATIONS, calculate, parse_entry


class MatrixInput(ft.Column):
    def __init__(self, name, on_focus):
        super().__init__()
        self.name = name
        self.on_focus = on_focus
        self.size = (2, 2)
        self.fields = []
        self.grid = ft.Row(scroll=ft.ScrollMode.AUTO)
        self.rows = self.size_picker("行")
        self.cols = self.size_picker("列")
        self.controls = [
            ft.Text(f"行列 {name}", size=18, weight=ft.FontWeight.BOLD),
            ft.Row([
                self.rows, self.cols,
                ft.OutlinedButton("表を貼り付け", on_click=self.show_paste),
            ], wrap=True),
            self.grid,
        ]
        self.resize(*self.size)

    def size_picker(self, label):
        return ft.Dropdown(
            label=label, value="2", width=76, menu_height=280,
            options=[ft.DropdownOption(str(i)) for i in range(1, 11)],
            on_select=self.change_size,
        )

    def change_size(self, _):
        self.resize(int(self.rows.value), int(self.cols.value))
        self.update()

    def resize(self, rows, cols, values=None):
        previous = self.fields
        self.rows.value, self.cols.value = str(rows), str(cols)
        self.size = (rows, cols)
        self.fields = []
        for row in range(rows):
            fields = []
            for col in range(cols):
                if values is None and row < len(previous) and col < len(previous[row]):
                    field = previous[row][col]
                else:
                    field = ft.TextField(
                        width=84, dense=True, hint_text="0",
                        tooltip=f"{self.name}[{row + 1}, {col + 1}]",
                        value=values[row][col] if values is not None else "",
                        on_focus=self.on_focus,
                    )
                fields.append(field)
            self.fields.append(fields)
        self.grid.controls = [ft.Column([ft.Row(row) for row in self.fields])]

    def matrix(self):
        values = []
        for row_number, row in enumerate(self.fields, 1):
            for col_number, field in enumerate(row, 1):
                try:
                    values.append(parse_entry(field.value or ""))
                except (ValueError, ArithmeticError, TypeError) as error:
                    raise ValueError(f"{self.name}[{row_number}, {col_number}] {error}") from error
        return sp.Matrix(*self.size, values)

    def show_paste(self, _):
        source = ft.TextField(multiline=True, min_lines=4, max_lines=10, autofocus=True)
        message = ft.Text(color=ft.Colors.RED_700)

        def apply(_):
            try:
                lines = (source.value or "").strip("\r\n").splitlines()
                if any("\t" in line for line in lines):
                    values = list(csv.reader(lines, delimiter="\t", strict=True))
                else:
                    values = list(csv.reader(lines, strict=True))
                if not values or not 1 <= len(values[0]) <= 10 or len(values) > 10:
                    raise ValueError("1〜10行、1〜10列の表を貼り付けてください。")
                if any(len(row) != len(values[0]) for row in values):
                    raise ValueError("各行の列数を揃えてください。")
            except (ValueError, csv.Error) as error:
                message.value = str(error)
                message.update()
                return
            self.resize(len(values), len(values[0]), values)
            self.update()
            self.page.pop_dialog()

        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(f"行列 {self.name} に貼り付け"),
            content=ft.Column([
                ft.Text("タブ区切りの表か、カンマ区切りの数値・式を貼り付けます。"),
                source,
                message,
            ], width=450, tight=True),
            actions=[
                ft.TextButton("キャンセル", on_click=lambda _: self.page.pop_dialog()),
                ft.Button("適用", on_click=apply),
            ],
        ))


class LinearAlgebraView(ft.Column):
    def __init__(self):
        super().__init__(visible=False, expand=True, scroll=ft.ScrollMode.AUTO)
        self.active_field = None
        self.a = MatrixInput("A", self.select_field)
        self.b = MatrixInput("B", self.select_field)
        self.controls = [
            ft.Row([
                ft.OutlinedButton("2×2", on_click=lambda _: self.preset(2)),
                ft.OutlinedButton("3×3", on_click=lambda _: self.preset(3)),
                ft.OutlinedButton("B を列ベクトルに", on_click=self.prepare_rhs),
            ], wrap=True),
            ft.Text("各サイズは1〜10。空欄は0。式の例  x+y、2*x、1/3、sqrt(2)"),
            ft.Row([
                ft.OutlinedButton(symbol, on_click=lambda _, token=symbol: self.insert(token))
                for symbol in ("x", "y", "z", "a", "b", "λ", "π", "i", "+", "−", "×", "÷", "^", "(", ")")
            ], wrap=True),
            self.a,
            self.b,
            ft.Text("演算", size=18, weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.Button(name, on_click=lambda _, op=name, both=requires_b: self.run(op, both))
                for name, requires_b in OPERATIONS
            ], wrap=True),
        ]

    def select_field(self, event):
        self.active_field = event.control

    def insert(self, token):
        visible_fields = [field for matrix in (self.a, self.b) for row in matrix.fields for field in row]
        if not any(field is self.active_field for field in visible_fields):
            self.active_field = self.a.fields[0][0]
        field = self.active_field
        field.value = (field.value or "") + token.translate(str.maketrans("−×÷", "-*/"))
        field.update()

    def preset(self, size):
        for matrix in (self.a, self.b):
            matrix.resize(size, size)
            matrix.update()

    def prepare_rhs(self, _):
        self.b.resize(self.a.size[0], 1)
        self.b.update()

    def run(self, operation, requires_b):
        try:
            a = self.a.matrix()
            b = self.b.matrix() if requires_b else None
            result = calculate(operation, a, b)
            controls = []
            if result.note:
                controls.append(ft.Text(result.note))
            if (a.free_symbols or (b is not None and b.free_symbols)) and operation in {
                "A⁻¹", "Ax = b", "行簡約 (RREF)", "rank(A)", "固有値・固有ベクトル"
            }:
                controls.append(ft.Text("文字の値によって、階数や解の個数などが変わる場合があります。"))
            for label, value in result.entries:
                controls.append(ft.Text(label, weight=ft.FontWeight.BOLD, selectable=True))
                controls.append(self.format_result(value))
        except (ValueError, ArithmeticError, MatrixError, np.linalg.LinAlgError) as error:
            controls = [ft.Text(str(error), color=ft.Colors.RED_700, selectable=True)]
        self.page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(operation),
            content=ft.Column(
                controls, width=min(720, max(220, (self.page.width or 800) - 100)),
                height=min(560, max(180, (self.page.height or 750) - 180)),
                scroll=ft.ScrollMode.AUTO,
            ),
            actions=[ft.TextButton("閉じる", on_click=lambda _: self.page.pop_dialog())],
        ))

    @staticmethod
    def format_result(value):
        if not isinstance(value, sp.MatrixBase):
            return ft.Text(str(value), selectable=True)
        table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(str(col + 1))) for col in range(value.cols)],
            rows=[
                ft.DataRow(cells=[
                    ft.DataCell(ft.Text(sp.sstr(entry, full_prec=False), selectable=True))
                    for entry in row
                ])
                for row in value.tolist()
            ],
        )
        return ft.Column([
            ft.Text(f"{value.rows} × {value.cols}"),
            ft.Row([table], scroll=ft.ScrollMode.AUTO),
        ])
