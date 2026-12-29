"""File converter tools. The functions have no screen code except show()."""
import base64
import io
import json
import os
import sqlite3
import tempfile
import re
import zipfile
from html import escape

import pandas as pd
import requests

import core


def read_csv(data):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, encoding=encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError("Cannot read the letters in this file.")


def json_table(data):
    content = json.loads(data.decode("utf-8-sig"))
    if isinstance(content, dict):
        content = next((v for v in content.values() if isinstance(v, list)), [content])
    return pd.json_normalize(content)


def database(data):
    """Every table in a SQLite database file."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "data.db")
        with open(path, "wb") as f:
            f.write(data)
        link = sqlite3.connect(path)
        try:
            names = [r[0] for r in link.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            return {n: pd.read_sql_query('SELECT * FROM "' + n.replace('"', '""') + '"', link) for n in names}
        finally:
            link.close()


def read_any(data, name):
    kind = name.lower().rsplit(".", 1)[-1]
    if kind in ("tsv", "txt"):
        return pd.read_csv(io.BytesIO(data), sep=None, engine="python", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if kind == "parquet":
        return pd.read_parquet(io.BytesIO(data))
    if kind == "xml":
        return pd.read_xml(io.BytesIO(data), parser="etree")
    if kind in ("db", "sqlite"):
        return max(database(data).values(), key=len)
    if name.lower().endswith(".xlsx"):
        return pd.read_excel(io.BytesIO(data))
    return json_table(data) if name.lower().endswith(".json") else read_csv(data)


def pdf_text(data):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n\n".join(page.extract_text() or "" for page in pdf.pages).strip()


def pdf_tables(data):
    import pdfplumber
    tables = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for rows in page.extract_tables():
                if len(rows) < 2:
                    continue
                head = []
                for i, cell in enumerate(rows[0]):
                    name = (cell or "").strip() or f"Column {i + 1}"
                    head.append(f"{name} {i + 1}" if name in head else name)
                tables.append(pd.DataFrame(rows[1:], columns=head).fillna(""))
    return tables


def photo_table(key, data, mime):
    body = {"contents": [{"parts": [
        {"text": "Copy the table in this picture as CSV. Return only the CSV. Do not invent or fix values. Leave unreadable cells empty."},
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}}]}]}
    for model in core.MODELS:
        try:
            reply = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  json=body, headers={"x-goog-api-key": key.strip()}, timeout=(10, 60))
            if reply.ok:
                text = reply.json()["candidates"][0]["content"]["parts"][0]["text"]
                text = "\n".join(line for line in text.splitlines() if not line.startswith("```"))
                return read_csv(text.encode("utf-8"))
        except Exception:
            pass
    raise RuntimeError("Could not read the picture. Try a clearer photo, or try again later.")


def downloads(st, table, name):
    st.dataframe(table.head(100))
    a, b = st.columns(2)
    a.download_button("Download CSV", table.to_csv(index=False).encode("utf-8-sig"), f"{name}.csv", key=f"c{name}")
    b.download_button("Download Excel", core.excel_report({"Data": table}), f"{name}.xlsx", key=f"x{name}")


GROUPS = {
    "PDF": [("PDF to text", "article", "PDF → TXT", "Copy the words out of a PDF."),
            ("PDF table to Excel or CSV", "table", "PDF → Excel", "Turn a PDF table into rows you can edit."),
            ("Text to PDF", "picture_as_pdf", "Text → PDF", "Make a PDF from a text file."),
            ("Excel or CSV to PDF", "print", "Table → PDF", "Make a printable PDF table.")],
    "Data formats": [(n, i, n.replace(" to ", " → "), d) for n, i, d in [
        ("Text or TSV to CSV", "notes", "Detects the separator."), ("CSV to TSV", "keyboard_tab", "Tab separated file."),
        ("Parquet to CSV", "database", "Open big-data files."), ("Table to Parquet", "compress", "Small, fast data file."),
        ("XML to CSV", "data_array", "Read simple XML records."), ("Table to XML", "code_blocks", "Make an XML file."),
        ("Table to HTML", "web", "A table for a web page."), ("Database to CSV", "storage", "All tables from SQLite.")]],
    "Spreadsheets": [("Excel to CSV", "swap_horiz", "Excel → CSV", "Save one sheet as CSV."),
                     ("CSV to Excel", "grid_on", "CSV → Excel", "Open your CSV as an Excel file."),
                     ("JSON to CSV", "data_object", "JSON → CSV", "Turn JSON data into a table."),
                     ("CSV to JSON", "code", "CSV → JSON", "Turn a table into JSON data.")],
    "Join and split": [("Join many files", "merge", "Join files", "Put many tables into one."),
                       ("Split one file into many", "call_split", "Split file", "Make one file for each group.")],
    "Pictures": [("Photo of a table to Excel", "photo_camera", "Photo → Excel", "AI reads a table from a photo."),
                 ("Table to picture", "image", "Table → Picture", "Save a table as an image.")],
}


def show(st):
    st.markdown("""<style>
[class*="st-key-card"]{background:#fff;border-radius:14px;min-height:215px;transition:translate .2s,box-shadow .2s}
[class*="st-key-card"]:hover{translate:0 -4px;box-shadow:0 12px 28px #0e9f4f2e}
</style>""", unsafe_allow_html=True)

    def choose(name):
        st.session_state["tool"] = name

    tool = st.session_state.get("tool")
    if tool:
        _, icon, label, text = next(t for items in GROUPS.values() for t in items if t[0] == tool)
        st.button("← All tools", on_click=choose, args=(None,))
        st.subheader(f":green[:material/{icon}:] {label}")
        st.caption(text)
        with st.container(border=True):
            run_tool(st, tool)
        return
    number = 0
    for group, items in GROUPS.items():
        st.subheader(group)
        for row in (items[i:i + 4] for i in range(0, len(items), 4)):
          for column, (name, icon, label, text) in zip(st.columns(4), row):
            number += 1
            with column, st.container(border=True, key=f"card{number}"):
                st.markdown(f"## :green[:material/{icon}:]")
                st.markdown(f"**{label}**")
                st.caption(text)
                st.button("Open", key=f"open{number}", on_click=choose, args=(name,), width="stretch")


def run_tool(st, tool):
    if tool in FORMATS:
        return formats(st, tool)
    if tool in REVERSE:
        return reverse(st, tool)
    types = {"PDF": ["pdf"], "Exc": ["xlsx"], "CSV": ["csv"], "JSO": ["json"], "Joi": ["csv", "xlsx", "json"], "Pho": ["png", "jpg", "jpeg"]}
    many = tool == "Join many files"
    upload = st.file_uploader("Choose your file", type=types[tool[:3]], accept_multiple_files=many, key=tool)
    if not upload:
        return
    try:
        if tool == "PDF to text":
            text = pdf_text(upload.getvalue())
            if not text:
                st.warning("No text found. This may be a scanned PDF (a picture).")
                return
            st.text_area("Text", text, height=300)
            st.download_button("Download TXT", text.encode("utf-8-sig"), "text.txt")
        elif tool == "PDF table to Excel or CSV":
            tables = pdf_tables(upload.getvalue())
            if not tables:
                st.warning("No table found. It works best with tables that have lines.")
            for number, table in enumerate(tables, 1):
                st.subheader(f"Table {number}")
                downloads(st, table, f"table_{number}")
        elif tool == "Excel to CSV":
            book = pd.ExcelFile(io.BytesIO(upload.getvalue()))
            sheet = st.selectbox("Sheet", book.sheet_names)
            downloads(st, book.parse(sheet, dtype=str, keep_default_na=False), "from_excel")
        elif tool == "Photo of a table to Excel":
            st.caption("The photo is sent to Google. Do not use private data.")
            st.image(upload)
            if st.button("Read the table"):
                try:
                    key = st.secrets["GEMINI_API_KEY"]
                except Exception:
                    st.error("The AI key is not set up.")
                    return
                st.session_state["photo"] = (upload.file_id, photo_table(key, upload.getvalue(), upload.type))
            saved = st.session_state.get("photo")
            if saved and saved[0] == upload.file_id:
                st.warning("Compare every number with the photo. AI can read numbers wrongly.")
                downloads(st, saved[1], "from_photo")
        elif many:
            downloads(st, core.combine([read_any(f.getvalue(), f.name) for f in upload]), "joined")
        else:
            downloads(st, read_any(upload.getvalue(), upload.name), "converted")
    except Exception as problem:
        st.error(f"Could not convert this file: {problem}")


def text_pdf(text):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    style, buffer = getSampleStyleSheet()["BodyText"], io.BytesIO()
    story = [Paragraph(escape(line), style) if line.strip() else Spacer(1, 10) for line in text.splitlines()]
    SimpleDocTemplate(buffer).build(story or [Spacer(1, 1)])
    return buffer.getvalue()


def table_pdf(table):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
    buffer = io.BytesIO()
    rows = [[str(x) for x in table.columns]] + table.fillna("").astype(str).values.tolist()
    style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, "grey"), ("FONTSIZE", (0, 0), (-1, -1), 8), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")])
    SimpleDocTemplate(buffer, pagesize=landscape(A4)).build([Table(rows, repeatRows=1, style=style)])
    return buffer.getvalue()


def table_png(table):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.load_default(size=16)
    rows = [[str(c) for c in table.columns]] + table.head(50).fillna("").astype(str).values.tolist()
    widths = [int(max(font.getlength(r[i][:40]) for r in rows)) + 24 for i in range(len(rows[0]))]
    image = Image.new("RGB", (sum(widths) + 1, 30 * len(rows) + 1), "white")
    pen = ImageDraw.Draw(image)
    for j, row in enumerate(rows):
        x = 0
        for width, cell in zip(widths, row):
            pen.rectangle([x, 30 * j, x + width, 30 * j + 30], outline="#999999", fill="#E3F5EA" if j == 0 else "white")
            pen.text((x + 10, 30 * j + 6), cell[:40], fill="black", font=font)
            x += width
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def split_zip(table, column):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for number, (value, part) in enumerate(table.groupby(column, dropna=False), 1):
            name = re.sub(r"[^\w-]+", "_", str(value))[:40]
            archive.writestr(f"{number}_{name}.csv", part.to_csv(index=False).encode("utf-8-sig"))
    return buffer.getvalue()


REVERSE = {"Excel or CSV to PDF": ["xlsx", "csv"], "Text to PDF": ["txt"], "CSV to JSON": ["csv"],
           "Split one file into many": ["csv", "xlsx"], "Table to picture": ["csv", "xlsx"]}


def reverse(st, tool):
    upload = st.file_uploader("Choose your file", type=REVERSE[tool], key=tool)
    if not upload:
        return
    try:
        if tool == "Text to PDF":
            data = upload.getvalue().decode("utf-8-sig", errors="replace")
            st.download_button("Download PDF", text_pdf(data), "text.pdf")
            return
        table = read_any(upload.getvalue(), upload.name)
        st.dataframe(table.head(100))
        if tool == "Excel or CSV to PDF":
            if len(table) > 2000 or len(table.columns) > 10:
                st.warning("Use up to 2,000 rows and 10 columns.")
            else:
                st.download_button("Download PDF", table_pdf(table), "table.pdf")
        elif tool == "CSV to JSON":
            st.download_button("Download JSON", table.to_json(orient="records", force_ascii=False, indent=2), "data.json")
        elif tool == "Table to picture":
            if len(table.columns) > 10:
                st.warning("Use a table with up to 10 columns.")
            else:
                st.caption("The picture shows the first 50 rows.")
                st.download_button("Download picture", table_png(table), "table.png")
        else:
            column = st.selectbox("Make one file for each", table.columns)
            if table[column].nunique(dropna=False) > 100:
                st.warning("That makes too many files. Choose another column.")
            else:
                st.download_button("Download ZIP", split_zip(table, column), "split.zip")
    except Exception as problem:
        st.error(f"Could not convert this file: {problem}")


FORMATS = {"Text or TSV to CSV": (["tsv", "txt"], "csv"), "CSV to TSV": (["csv"], "tsv"), "Parquet to CSV": (["parquet"], "csv"),
           "Table to Parquet": (["csv", "xlsx"], "parquet"), "XML to CSV": (["xml"], "csv"), "Table to XML": (["csv", "xlsx"], "xml"),
           "Table to HTML": (["csv", "xlsx"], "html"), "Database to CSV": (["db", "sqlite"], "zip")}


def convert_to(table, kind):
    if kind == "csv":
        return table.to_csv(index=False).encode("utf-8-sig")
    if kind == "tsv":
        return table.to_csv(index=False, sep="\t").encode("utf-8-sig")
    if kind == "parquet":
        return table.to_parquet(index=False)
    if kind == "html":
        return "<meta charset='utf-8'>" + table.to_html(index=False)
    table = table.copy()
    table.columns = [f"c_{i}_" + re.sub(r"\W+", "_", str(n)) for i, n in enumerate(table.columns)]
    table.columns = [n.split("_", 2)[2] if n.split("_", 2)[2].isidentifier() else n for n in table.columns]
    return table.to_xml(index=False, parser="etree")


def formats(st, tool):
    types, kind = FORMATS[tool]
    upload = st.file_uploader("Choose your file", type=types, key=tool)
    if not upload:
        return
    try:
        if kind == "zip":
            tables = database(upload.getvalue())
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                for number, (name, table) in enumerate(tables.items(), 1):
                    archive.writestr(f"{number}_{re.sub(r'[^A-Za-z0-9_-]+', '_', name)}.csv", convert_to(table, "csv"))
            st.success(f"{len(tables)} tables found.")
            st.download_button("Download ZIP", buffer.getvalue(), "tables.zip")
        else:
            table = read_any(upload.getvalue(), upload.name)
            st.dataframe(table.head(100))
            st.download_button(f"Download {kind.upper()}", convert_to(table, kind), f"converted.{kind}")
    except Exception as problem:
        st.error(f"Could not convert this file: {problem}")
