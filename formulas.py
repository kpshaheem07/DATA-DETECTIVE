"""Safe Excel-style formulas such as =SUM(A1:A5) or =IF(B1>50,"Pass","Fail")."""
import ast
import io
import operator
import re

import openpyxl
from openpyxl.utils import column_index_from_string as to_index

import core

MATH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
TEST = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
FUNCTIONS = {"SUM": sum, "AVERAGE": lambda v: sum(v) / len(v), "MIN": min, "MAX": max, "COUNT": len}
REF = r"\b([A-Z]{1,2})([1-9]\d{0,4})\b"


def number(value):
    if value == "":
        return 0.0
    result = core.to_number(__import__("pandas").Series([str(value)])).iat[0]
    if result != result:
        raise ValueError("not a number")
    return float(result)


def results(table):
    """A copy of the table with every formula replaced by its answer."""
    done, busy = {}, set()

    def cell(row, col):
        if not (0 <= row < len(table) and 0 <= col < len(table.columns)):
            return ""
        if (row, col) not in done:
            text = str(table.iat[row, col])
            if not text.startswith("="):
                return text
            if (row, col) in busy:
                raise ValueError("circle")
            busy.add((row, col))
            try:
                done[row, col] = solve(text[1:])
            except ZeroDivisionError:
                done[row, col] = "#DIV/0!"
            except Exception:
                done[row, col] = "#ERROR"
            busy.discard((row, col))
        return done[row, col]

    def solve(text):
        text = text.replace("<>", "!=").replace("^", "**")
        text = re.sub(r"(?<![<>=!])=(?!=)", "==", text)
        text = re.sub(REF + ":" + REF, r'RANGE("\1",\2,"\3",\4)', text.strip(), flags=re.I)
        text = re.sub(REF + r'(?!")', r'CELL("\1",\2)', text, flags=re.I)
        return walk(ast.parse(text, mode="eval").body)

    def walk(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BinOp):
            a, b = number(walk(node.left)), number(walk(node.right))
            if isinstance(node.op, ast.Pow) and abs(b) > 100:
                raise ValueError("too big")
            return MATH[type(node.op)](a, b)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -number(walk(node.operand))
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            a, b = walk(node.left), walk(node.comparators[0])
            if not (isinstance(a, str) and isinstance(b, str)):
                a, b = number(a), number(b)
            return TEST[type(node.ops[0])](a, b)
        name = node.func.id.upper()
        if name == "CELL":
            value = cell(node.args[1].value - 1, to_index(node.args[0].value) - 1)
            if str(value).startswith("#"):
                raise ValueError("error in a used cell")
            return value
        if name == "IF":
            return walk(node.args[1] if walk(node.args[0]) else node.args[2])
        if name == "ROUND":
            return round(number(walk(node.args[0])), int(number(walk(node.args[1]))) if len(node.args) > 1 else 0)
        if name == "ABS":
            return abs(number(walk(node.args[0])))
        values = []
        for arg in node.args:
            if isinstance(arg, ast.Call) and arg.func.id == "RANGE":
                c1, r1, c2, r2 = (a.value for a in arg.args)
                for r in range(r1 - 1, min(r2, len(table))):
                    for c in range(to_index(c1) - 1, min(to_index(c2), len(table.columns))):
                        value = cell(r, c)
                        try:
                            if value != "":
                                values.append(number(value))
                        except ValueError:
                            pass
            else:
                values.append(number(walk(arg)))
        return FUNCTIONS[name](values)

    out = table.astype(object).copy()
    for r in range(len(table)):
        for c in range(len(table.columns)):
            value = cell(r, c)
            out.iat[r, c] = f"{value:.10g}" if isinstance(value, float) else str(value)
    return out


def excel_file(table):
    """An .xlsx that keeps working formulas. Row numbers move down one, below the headings."""
    answers, book = results(table), openpyxl.Workbook()
    sheet = book.active
    for c, name in enumerate(table.columns, 1):
        sheet.cell(1, c, str(name)).data_type = "s"
    for r in range(len(table)):
        for c in range(len(table.columns)):
            text = str(table.iat[r, c])
            if text.startswith("=") and not str(answers.iat[r, c]).startswith("#"):
                sheet.cell(r + 2, c + 1, re.sub(REF, lambda m: f"{m[1].upper()}{int(m[2]) + 1}", text, flags=re.I))
            elif text:
                try:
                    plain = text.lstrip("-")
                    value = float(text) if not (plain.startswith("0") and plain[1:2].isdigit()) else text
                except ValueError:
                    value = text
                sheet.cell(r + 2, c + 1, value)
                if isinstance(value, str):
                    sheet.cell(r + 2, c + 1).data_type = "s"
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
