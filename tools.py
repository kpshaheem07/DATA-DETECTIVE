"""Mistake Finder, file comparison and the task start page."""
import difflib

import pandas as pd

import convert
import core


def mistakes(df, dayfirst=True):
    """Values that look wrong. They are suspects only; the user decides."""
    found = []

    def add(pos, col, problem, suggestion=""):
        found.append({"Fix": False, "Row": pos + 1, "Column": col, "Value": str(df[col].iat[pos]), "Why": problem, "New value": str(suggestion)})

    for col in df.columns:
        values = df[col].reset_index(drop=True)
        filled = values.dropna()
        filled = filled[~filled.astype(str).str.strip().isin(["", "Unknown"])]
        name = str(col).lower()
        if filled.empty:
            continue
        if any(w in name for w in ("date", "day", "joined", "birth")):
            when = core.to_date(filled, dayfirst)
            for pos, day in when.items():
                if pd.isna(day):
                    add(pos, col, "This is not a date")
                elif day > pd.Timestamp.now():
                    add(pos, col, "This date is in the future")
            continue
        number = core.to_number(filled)
        if number.notna().mean() >= 0.9:
            if set(name.replace("_", " ").split()) & {"id", "no", "number", "phone", "code", "order"}:
                continue
            low, high = number.quantile([0.25, 0.75])
            gap = 3 * (high - low)
            usual_positive = (number.dropna() >= 0).mean() >= 0.9
            for pos, x in number.items():
                if pd.isna(x):
                    add(pos, col, "This is not a number")
                elif x < 0 and (usual_positive or any(w in name for w in ("price", "amount", "qty", "quantity", "marks", "age"))):
                    add(pos, col, "Below zero is unusual here", f"{-x:g}")
                elif gap and (x > high + gap or x < low - gap):
                    small = x / 10
                    add(pos, col, "Far from the other values", f"{small:g}" if low - gap <= small <= high + gap else "")
            continue
        words = filled.astype(str).str.strip()
        counts = words.value_counts()
        common = [w for w, n in counts.items() if n >= 3]
        if not 0 < len(common) <= 50:
            continue
        for pos, word in words.items():
            if counts[word] <= 2 and not any(c.isdigit() for c in word):
                close = difflib.get_close_matches(word, common, 1, 0.75)
                if close:
                    add(pos, col, f"Looks like a spelling mistake for {close[0]}", close[0])
    return found[:200]


def compare_files(old, new, key):
    """Returns added rows, removed rows and changed values, matched by the key column."""
    old, new = (t.fillna("").astype(str).apply(lambda s: s.str.strip()) for t in (old, new))
    if old[key].duplicated().any() or new[key].duplicated().any():
        raise ValueError(f"'{key}' repeats. Choose a column that is different on every row.")
    a, b = old.set_index(key), new.set_index(key)
    changes = []
    for col in a.columns.intersection(b.columns):
        both = a.index.intersection(b.index)
        x, y = a.loc[both, col], b.loc[both, col]
        different = (x != y) & ~(core.to_number(x) == core.to_number(y))
        changes += [{key: i, "Column": col, "Before": x[i], "After": y[i]} for i in both[different.values]]
    return new[~new[key].isin(a.index)], old[~old[key].isin(b.index)], pd.DataFrame(changes)


def compare_page(st):
    left, right = st.columns(2)
    types = ["csv", "xlsx", "json", "tsv"]
    first = left.file_uploader("Old file", type=types, key="old_file")
    second = right.file_uploader("New file", type=types, key="new_file")
    if st.checkbox("Use the sample files"):
        old, new = (pd.read_csv(f"{n}_marks.csv", dtype=str) for n in ("old", "new"))
    elif first and second:
        old, new = (convert.read_any(f.getvalue(), f.name) for f in (first, second))
    else:
        st.info("Add both files. Example: last month's list and this month's list.")
        return
    shared = [c for c in old.columns if c in new.columns]
    if not shared:
        st.error("The two files have no column with the same name.")
        return
    key = st.selectbox("Which column is different on every row? (ID, order number)", shared)
    try:
        added, removed, changed = compare_files(old, new, key)
    except ValueError as error:
        st.error(str(error))
        return
    for label, table in (("Changed values", changed), ("Added rows", added), ("Removed rows", removed)):
        st.subheader(f"{label}: {len(table)}")
        if len(table):
            st.dataframe(table, hide_index=True)
            st.download_button(f"Download {label.lower()}", table.to_csv(index=False).encode("utf-8-sig"), f"{label.lower().replace(' ', '_')}.csv")


TASKS = [("Data entry", "edit_square", "Enter data", "Type or paste a new table."),
         ("Auto dashboard", "grid_view", "Understand a file", "See what is inside."),
         ("Find mistakes", "troubleshoot", "Find mistakes", "Spot values that look wrong."),
         ("Clean data", "cleaning_services", "Clean a file", "Fix spelling, dates and repeats."),
         ("Compare files", "difference", "Compare two files", "See what changed."),
         ("Home", "dashboard", "Study sales", "Totals, charts and changes."),
         ("Convert files", "sync_alt", "Convert a file", "PDF, Excel, CSV and more.")]


def start_page(st, go):
    for row in (TASKS[i:i + 3] for i in range(0, len(TASKS), 3)):
        for column, (page, icon, name, text) in zip(st.columns(3), row):
            with column, st.container(border=True):
                st.markdown(f"### :green[:material/{icon}:] {name}")
                st.caption(text)
                st.button("Open", key=f"task_{page}", on_click=go, args=(page,), width="stretch")
