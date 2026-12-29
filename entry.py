"""Data entry: a spreadsheet-style page."""
import pandas as pd
from openpyxl.utils import get_column_letter

import convert
import core
import formulas
import tools

TEMPLATES = {"Blank": list("ABCDEFGHIJ"), "Sales": ["Date", "Product", "Region", "Quantity", "Price"],
             "Student marks": ["ID", "Name", "Class", "Marks"], "Stock": ["Item", "In stock", "Reorder level"],
             "Expenses": ["Date", "Category", "Note", "Amount"]}


def blank(columns, rows=20):
    return pd.DataFrame([[""] * len(columns)] * rows, columns=columns)


def as_text(table):
    return table.astype(object).fillna("").astype(str).reset_index(drop=True)


def filled(table):
    table = as_text(table)
    return table[(table.apply(lambda s: s.str.strip()) != "").any(axis=1)].reset_index(drop=True)


def calculate(table, first, sign, second):
    a, b = core.to_number(table[first]), core.to_number(table[second])
    result = {"+": a + b, "−": a - b, "×": a * b, "÷": a / b.where(b != 0)}[sign]
    return result.round(2).map(lambda v: "" if pd.isna(v) else f"{v:g}" if abs(v) < 1e6 else f"{v:.2f}")


def totals(table):
    rows = []
    for col in table.columns:
        number = core.to_number(table[col]).dropna()
        if len(number) and len(number) >= 0.8 * (table[col] != "").sum():
            rows.append({"Column": col, "Sum": number.sum(), "Average": round(number.mean(), 2), "Lowest": number.min(), "Highest": number.max()})
    return pd.DataFrame(rows)


def page(st, use):
    state = st.session_state

    def load(table):
        state["sheet_base"] = state["sheet_now"] = as_text(table)
        state["sheet_v"] = state.get("sheet_v", 0) + 1
        st.rerun()

    with st.expander("Start a new table or open a file"):
        choice = st.selectbox("Template", list(TEMPLATES))
        if st.button("Start new (replaces the table below)"):
            load(blank(TEMPLATES[choice]))
        upload = st.file_uploader("Open a file", type=["csv", "xlsx", "json"], key="entry_file")
        if upload and st.button("Open this file"):
            load(convert.read_any(upload.getvalue(), upload.name))
    if "sheet_base" not in state:
        state["sheet_base"] = blank(TEMPLATES["Blank"])
    key = f"grid{state.get('sheet_v', 0)}"
    if key not in state and "sheet_now" in state:
        state["sheet_base"] = state["sheet_now"]
    st.caption("Click a cell to type. Paste from Excel with Ctrl+V. Add rows at the bottom; tick rows to delete them.")
    base = state["sheet_base"].copy()
    base.index = pd.RangeIndex(1, len(base) + 1)
    labels = {c: f"{get_column_letter(i)}" if c == get_column_letter(i) else f"{get_column_letter(i)}: {c}" for i, c in enumerate(base.columns, 1)}
    edited = st.data_editor(base, num_rows="dynamic", width="stretch", height=520, key=key, column_config=labels)
    state["sheet_now"] = as_text(edited)
    table = state["sheet_now"]

    columns, maths, find = st.tabs(["Columns", "Calculate and sort", "Search"])
    with columns:
        name = st.text_input("Column name").strip()
        target = st.selectbox("Selected column", table.columns)
        a, b, c = st.columns(3)
        if a.button("Add column", disabled=not name or name in table.columns):
            load(table.assign(**{name: ""}))
        if b.button("Rename selected", disabled=not name or name in table.columns):
            load(table.rename(columns={target: name}))
        if c.button("Delete selected", disabled=len(table.columns) < 2):
            load(table.drop(columns=target))
    with maths:
        a, b, c = st.columns(3)
        first = a.selectbox("First column", table.columns)
        sign = b.selectbox("Action", ["×", "+", "−", "÷"])
        second = c.selectbox("Second column", table.columns, len(table.columns) - 1)
        new = f"{first} {sign} {second}"
        if st.button("Add result column", disabled=new in table.columns):
            load(table.assign(**{new: calculate(formulas.results(table), first, sign, second)}))
        st.caption("Results do not update by themselves. Delete the column and add it again after changes.")
        by = st.selectbox("Sort by", table.columns)
        down = st.checkbox("Largest or last first")
        if st.button("Sort (formulas become plain values)"):
            data = filled(formulas.results(table))
            numbers = core.to_number(data[by])
            order = numbers if numbers.notna().any() else data[by].str.lower()
            load(data.loc[order.sort_values(ascending=not down).index])
    with find:
        word = st.text_input("Find in any cell").strip()
        if word:
            hits = table[table.apply(lambda s: s.str.contains(word, case=False, regex=False)).any(axis=1)]
            st.write(f"{len(hits)} rows found")
            st.dataframe(hits)

    answers = formulas.results(table)
    if table.apply(lambda s: s.str.startswith("=")).any().any():
        st.subheader("Answers")
        shown = answers.copy()
        shown.index = pd.RangeIndex(1, len(shown) + 1)
        st.dataframe(shown[(shown != "").any(axis=1)], column_config=labels, width="stretch")
    data = filled(answers)
    if data.empty:
        return
    summary = totals(data)
    if len(summary):
        st.subheader("Totals")
        st.dataframe(summary, hide_index=True)
    suspects = tools.mistakes(data)
    if suspects:
        st.subheader(f"Please check {len(suspects)} values")
        st.dataframe(pd.DataFrame(suspects)[["Row", "Column", "Value", "Why"]], hide_index=True)
    st.subheader("Save your work")
    st.caption("Download before closing. The table is not saved anywhere else.")
    a, b, c = st.columns(3)
    a.download_button("Download Excel", formulas.excel_file(table), "my_table.xlsx")
    b.download_button("Download CSV", data.to_csv(index=False).encode("utf-8-sig"), "my_table.csv")
    if c.button("Analyse this table", type="primary"):
        use(data.to_csv(index=False).encode("utf-8"))
        st.rerun()
