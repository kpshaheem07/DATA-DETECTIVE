import json
import hmac
import io
from pathlib import Path
from html import escape

import altair as alt
import pandas as pd
import streamlit as st
import convert
import core
import entry
import extra
import tools

st.set_page_config(page_title="Data Detective", page_icon=":material/table_chart:", layout="wide")
st.markdown("""<style>
body{background:#F6F7F9}
.stApp{background:transparent}
.block-container{max-width:1160px;padding-top:3.5rem}
h2{font-size:28px!important;font-weight:600!important;letter-spacing:-.02em;border-bottom:1px solid #E3E6EA;padding-bottom:12px!important}
h3{font-size:16px!important;font-weight:600!important}
[data-testid="stSidebar"] button{justify-content:flex-start;transition:padding-left .18s ease,background .18s ease}
[data-testid="stSidebar"] button:hover{padding-left:16px}
.stButton button,.stDownloadButton button{font-weight:500;transition:transform .12s ease,box-shadow .2s ease,padding-left .18s ease}
.stButton button:active,.stDownloadButton button:active{transform:scale(.98)}
.kpis,.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:8px 0 20px}
.kpi,.card,.health,.facts{background:#fff;border:1px solid #E3E6EA;border-radius:10px;color:#16191D}
.kpi,.card{padding:16px 18px;transition:border-color .2s ease,box-shadow .2s ease}
.kpi:hover,.card:hover{border-color:#1A7F54;box-shadow:0 6px 18px #10182812}
.kpi span{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:#66707B}
.kpi b,.card b{display:block;font-size:26px;font-weight:600;font-variant-numeric:tabular-nums}
.health{display:flex;gap:20px;align-items:center;padding:16px 20px;margin:8px 0 16px}
.health>b{font-size:38px;font-weight:600}
.meter{height:4px;border-radius:4px;background:#E3E6EA;margin-top:8px;width:min(360px,50vw)}
.meter i{display:block;height:100%;border-radius:4px;background:#1A7F54;animation:grow .9s cubic-bezier(.2,.7,.2,1) both}
.facts{padding:4px 18px;margin-bottom:16px}
.fact{padding:11px 0;border-bottom:1px solid #EEF0F2}
.facts .fact:last-child{border:0}
.fact.bad{color:#A8341C}
.board{margin-bottom:12px}
.question{margin-bottom:12px}
.question b{display:block;font-size:40px;font-weight:600}
.kpi,.card,.health,.facts,.fact,[data-testid="stVegaLiteChart"],[data-testid="stDataFrame"]{animation:in .35s ease both}
.kpi:nth-child(2),.card:nth-child(2){animation-delay:.05s}
.kpi:nth-child(3),.card:nth-child(3){animation-delay:.1s}
.kpi:nth-child(4),.card:nth-child(4){animation-delay:.15s}
@keyframes in{from{opacity:0;transform:translateY(6px)}}
@keyframes grow{from{width:0}}
[data-testid="stVegaLiteChart"]{animation:reveal 1.1s cubic-bezier(.2,.7,.2,1) both!important}
@keyframes reveal{from{clip-path:inset(0 100% 0 0);opacity:.2}to{clip-path:inset(0 0 0 0);opacity:1}}
@media (max-width:640px){.block-container{padding:3.5rem 1rem}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>""", unsafe_allow_html=True)


RIPPLE = """<script>
(() => {
  if (document.getElementById("ripple")) return;
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.id = "ripple";
  c.style.cssText = "position:fixed;left:0;top:0;z-index:-1;pointer-events:none";
  document.body.appendChild(c);
  const cw = 11, ch = 19, text = "CLEAN YOUR DATA . FIND THE CLUES . SEE WHAT CHANGED . ", marks = ".,:;-~=+*%#@";
  let W, H, cols, rows, now_, old, last = 0;
  function resize() {
    W = c.width = innerWidth; H = c.height = innerHeight;
    cols = Math.ceil(W / cw); rows = Math.ceil(H / ch);
    now_ = new Float32Array(cols * rows); old = new Float32Array(cols * rows);
  }
  function drop(x, y, power) {
    const i = Math.floor(x / cw), j = Math.floor(y / ch);
    if (i > 0 && j > 0 && i < cols - 1 && j < rows - 1) now_[j * cols + i] += power;
  }
  addEventListener("resize", resize);
  addEventListener("pointermove", e => drop(e.clientX, e.clientY, 0.7));
  addEventListener("pointerdown", e => drop(e.clientX, e.clientY, 3));
  function frame(t) {
    requestAnimationFrame(frame);
    if (t - last < 33 || c.style.display === "none") return;
    last = t;
    if (Math.random() < 0.008) drop(Math.random() * W, Math.random() * H, 4);
    for (let j = 1; j < rows - 1; j++)
      for (let i = 1; i < cols - 1; i++) {
        const k = j * cols + i;
        old[k] = ((now_[k - 1] + now_[k + 1] + now_[k - cols] + now_[k + cols]) / 2 - old[k]) * 0.95;
      }
    [now_, old] = [old, now_];
    g.clearRect(0, 0, W, H);
    g.font = "15px monospace";
    for (let j = 0; j < rows; j++)
      for (let i = 0; i < cols; i++) {
        const k = j * cols + i, v = now_[k], a = Math.abs(v);
        const moving = a > 0.12;
        g.fillStyle = moving ? (v > 0 ? "rgba(14,159,79," : "rgba(10,90,50,") + Math.min(0.22, 0.05 + a * 0.14) + ")" : "rgba(17,17,17,.025)";
        g.fillText(moving ? marks[Math.min(marks.length - 1, Math.floor(a * 8))] : text[k % text.length], i * cw, j * ch + 15);
      }
  }
  resize();
  requestAnimationFrame(frame);
})();
</script>"""


def title(name, what, do):
    arabic = st.session_state.get("language") == "العربية"
    st.header(extra.ARABIC.get(name, name) if arabic else name)
    st.caption(f"{what} {do}")


try:
    users = dict(st.secrets["users"])
except Exception:
    users = {}
try:
    password = str(st.secrets["APP_PASSWORD"])
except Exception:
    password = ""
if (users or password) and not st.session_state.get("signed_in"):
    title("Sign in", "This app is private.", "Enter your details to continue.")
    name = st.text_input("Username") if users else ""
    entered = st.text_input("Password", type="password")
    expected = str(users.get(name, "")) if users else password
    if entered and expected and hmac.compare_digest(entered.encode(), expected.encode()):
        st.session_state["signed_in"] = True
        st.rerun()
    elif entered:
        st.error("Wrong username or password.")
    st.stop()

class Sample(io.BytesIO):
    def __init__(self, name):
        typed = name == "typed.csv"
        super().__init__(st.session_state["typed"] if typed else (Path(__file__).parent / name).read_bytes())
        self.name, self.file_id = name, f"{name}{st.session_state.get('typed_v', 0) if typed else ''}"


def use_sample(name):
    st.session_state.update(sample=name, page="Auto dashboard")


def use_typed(data):
    st.session_state.update(typed=data, typed_v=st.session_state.get("typed_v", 0) + 1, sample="typed.csv", page="Auto dashboard")


MENU = {"": [("Start", "home")],
        "Your file": [("Data entry", "edit_square"), ("Auto dashboard", "grid_view"), ("Find mistakes", "troubleshoot"), ("Check data", "fact_check"), ("Clean data", "cleaning_services")],
        "Sales only": [("Home", "dashboard"), ("Charts", "bar_chart"), ("Find problems", "search_insights"),
                       ("Forecast", "trending_up"), ("Customers", "group"), ("Report", "description")],
        "More tools": [("Compare files", "difference"), ("Ask AI", "forum"), ("Convert files", "sync_alt")]}
LABELS = {"Auto dashboard": "Overview", "Home": "Sales summary", "Find problems": "What changed"}
WORDS = """**Row:** one record, such as one sale or one student.

**Column:** one kind of information, such as Date or Marks.

**Empty cell:** a box with nothing in it.

**Repeated row:** the same record written twice.

**Average:** all the numbers added, then divided by how many there are.

**Forecast:** a rough guess about the future."""


def go(name):
    st.session_state["page"] = name


with st.sidebar:
    st.subheader("Data Detective")
    files = st.file_uploader("Add one or more files", type=["csv", "xlsx", "json", "tsv", "parquet", "db", "sqlite", "ddp"], accept_multiple_files=True)
    st.selectbox("Language / اللغة", ["English", "العربية"], key="language")
    page = st.session_state.get("page", "Start")
    for group, items in MENU.items():
        if group:
            st.caption(group.upper())
        for name, icon in items:
            st.button(extra.ARABIC.get(name, name) if st.session_state.get("language") == "العربية" else LABELS.get(name, name), icon=f":material/{icon}:", key=f"nav_{name}", on_click=go, args=(name,),
                      type="primary" if name == page else "tertiary", width="stretch")
    show = st.toggle("Ripple background", value=True)
if show:
    st.html(RIPPLE, unsafe_allow_javascript=True)
st.html("<script>const e = document.getElementById('ripple'); if (e) e.style.display = '"
        + ("block" if show else "none") + "';</script>", unsafe_allow_javascript=True)
if not files and st.session_state.get("sample"):
    files = [Sample(st.session_state["sample"])]
    st.sidebar.button("Close sample", on_click=use_sample, args=(None,))
if page == "Start":
    title("What do you want to do?", "Pick any task. There is no fixed order.", "")
    tools.start_page(st, go)
    st.stop()
if page == "Data entry":
    title("Data entry", "Type, paste and calculate, like a spreadsheet.", "")
    if files:
        st.info("To analyse a typed table, first remove the uploaded file in the side menu.")
    sheet, simple = st.tabs(["Spreadsheet", "Simple table (checks and analysis)"])
    with sheet:
        html = Path(__file__).with_name("sheet.html").read_text(encoding="utf-8")
        if hasattr(st, "iframe"):
            st.iframe(html, height=640)
        else:
            import streamlit.components.v1 as components
            components.html(html, height=640)
        st.caption("Your sheet is kept in this browser. Download it to save a copy. To analyse it, download CSV and add it in the side menu.")
    with simple:
        entry.page(st, use_typed)
    st.stop()
if page == "Compare files":
    title("Compare files", "Shows added, removed and changed rows.", "")
    tools.compare_page(st)
    st.stop()
if page == "Convert files":
    title("Convert files", "Changes a file into another type.", "Choose a tool, then add your file.")
    convert.show(st)
    st.stop()
if not files:
    st.header("Check, clean and understand a table")
    st.write("Add a CSV or Excel file from the left menu, or open a sample.")
    a, b = st.columns(2)
    a.button("Open sales sample", on_click=use_sample, args=("test_sales.csv",), type="primary", width="stretch")
    b.button("Open student sample", on_click=use_sample, args=("students_sample.csv",), width="stretch")
    with st.expander("How to use this app"):
        st.markdown("1. Add your file on the left, or try a sample.\n2. **Overview** shows what is inside. It works with any table.\n3. **Clean data** fixes mistakes.\n4. **Ask AI** answers your questions.\n5. **Report** saves the results (needs a date and a number column).")
    st.stop()

ids = "-".join(f.file_id for f in files)
names = ", ".join(f.name for f in files)
if st.session_state.get("file_id") != ids:
    try:
        if len(files) == 1 and files[0].name.lower().endswith(".ddp"):
            history = extra.open_project(files[0].getvalue())
        else:
            first = core.combine([core.load(f, f.name) if f.name.lower().endswith((".csv", ".xlsx")) else convert.read_any(f.getvalue(), f.name).rename(columns=lambda x: str(x).strip()) for f in files])
            history = [("Original file", first, None)]
    except Exception as error:
        st.error(f"Could not read the files: {error}")
        st.stop()
    st.session_state.update(file_id=ids, steps=history)

steps = st.session_state.steps
df = steps[-1][1]
st.sidebar.download_button("Save project", extra.save_project(steps), "my_project.ddp", icon=":material/save:", width="stretch")
if df.empty or len(df.columns) < 2:
    st.error("The file needs rows and at least two columns.")
    st.stop()


def guess(words):
    return next((i for w in words for i, c in enumerate(df.columns) if w in c.lower()), 0)


def best(words, reader):
    """Prefer a column with a matching name, but only if its values can be read."""
    good_columns = []
    for i, c in enumerate(df.columns):
        sample = df[c].dropna().head(50)
        words_in_name = str(c).lower()
        if len(sample) and reader(sample).notna().mean() > 0.8 and not words_in_name.endswith("id") and "order" != words_in_name:
            good_columns.append(i)
    return next((i for w in words for i in good_columns if w in str(df.columns[i]).lower()), good_columns[0] if good_columns else 0)


with st.sidebar:
    st.caption("Sales pages use these columns")
    date = st.selectbox("Date", df.columns, best(["date"], core.to_date))
    value = st.selectbox("Money", df.columns, best(["amount", "revenue", "total", "sales", "price", "marks"], core.to_number))
    dayfirst = st.checkbox("Day comes first (05/11 is 5 November)", value=True)

good, skipped = core.monthly(df, date, value, dayfirst)
if len(core.currencies(df[value])) > 1:
    st.error("This money column mixes currencies: " + ", ".join(core.currencies(df[value])) + ". Totals will be wrong until you convert them.")
unclear = int(core.unclear_dates(df[date]).sum())
if unclear:
    st.warning(f"{unclear} dates are not counted: the column mixes day/month and month/day, so they cannot be trusted.")
ready = date != value and len(good) > 0
if not ready and page not in ("Auto dashboard", "Find mistakes", "Check data", "Clean data", "Ask AI"):
    st.warning("This page needs a column with dates and a column with money. Choose them on the left under 'Sales pages use these columns'.")
    st.write("Your file has these columns: " + ", ".join(map(str, df.columns)))
    st.button("Open Overview (works with any file)", on_click=go, args=("Auto dashboard",))
    st.stop()
totals = good.groupby("_month")["_value"].sum()
groups = [c for c in df.columns if c not in (date, value)]
small = [c for c in groups if df[c].nunique() <= 20]


def run(*actions):
    new = df
    for label, op in actions:
        new = core.apply(new, op)
        steps.append((label, new, op))
    st.rerun()


def draw(c, height=340):
    c = c.properties(height=height, background="#FFFFFF").configure_view(strokeWidth=0).configure_axis(
        labelColor="#66707B", titleColor="#66707B", gridColor="#EEF0F3", gridDash=[3, 4], domain=False, ticks=False, labelFontSize=12, labelPadding=10)
    st.altair_chart(c, width="stretch", theme=None)


def fade(x1, x2, y1, y2, start, end):
    return alt.Gradient(gradient="linear", stops=[alt.GradientStop(color=start, offset=0), alt.GradientStop(color=end, offset=1)], x1=x1, x2=x2, y1=y1, y2=y2)


def chart(kind, data, column=None):
    money = alt.Y("Sales:Q", title=None, axis=alt.Axis(format="~s", tickCount=5))
    tips = [alt.Tooltip("Name:N"), alt.Tooltip("Sales:Q", format=",.0f")]
    hover = alt.selection_point(on="pointerover", clear="pointerout", fields=["Name"])
    up = fade(0, 0, 1, 0, "#1A7F54", "#5BD6A0")
    with st.container(border=True):
        if kind == "Line by month":
            st.subheader("Sales by month")
            d = data.groupby("_month")["_value"].sum().reset_index()
            d.columns = ["Month", "Sales"]
            d["Month"] = d["Month"].map(core.month_name)
            base = alt.Chart(d).encode(x=alt.X("Month:N", sort=None, title=None, scale=alt.Scale(padding=0.3), axis=alt.Axis(labelAngle=0)), y=money,
                                       tooltip=["Month", alt.Tooltip("Sales:Q", format=",.0f")])
            draw(alt.layer(base.mark_area(interpolate="monotone", color=fade(0, 0, 1, 0, "#FFFFFF", "#9BE3C1"), opacity=0.55),
                           base.mark_line(interpolate="monotone", color="#1A7F54", strokeWidth=3.5, strokeCap="round"),
                           base.mark_circle(size=130, color="#FFFFFF", stroke="#1A7F54", strokeWidth=3, opacity=1),
                           base.mark_text(dy=-18, fontSize=13, fontWeight=600, color="#16191D").encode(text=alt.Text("Sales:Q", format=",.0f"))))
            top, low = d.loc[d["Sales"].idxmax()], d.loc[d["Sales"].idxmin()]
            st.caption(f"Best month: {top['Month']} ({top['Sales']:,.0f}). Weakest month: {low['Month']} ({low['Sales']:,.0f}).")
        elif kind in ("Bar", "Pie"):
            st.subheader(f"Sales by {column}")
            d = data.groupby(data[column].astype(str))["_value"].sum().sort_values(ascending=False).head(12).reset_index()
            d.columns = ["Name", "Sales"]
            if kind == "Bar":
                base = alt.Chart(d).encode(y=alt.Y("Name:N", sort=None, title=None),
                                           x=alt.X("Sales:Q", title=None, axis=None, scale=alt.Scale(domain=[min(0, d["Sales"].min()), max(1, d["Sales"].max()) * 1.18])), tooltip=tips)
                bars = base.mark_bar(cornerRadiusEnd=10, size=22, color=fade(0, 1, 0, 0, "#1A7F54", "#5BD6A0")).encode(
                    opacity=alt.condition(hover, alt.value(1), alt.value(0.4))).add_params(hover)
                draw(alt.layer(bars, base.mark_text(align="left", dx=10, fontSize=13, fontWeight=600).encode(text=alt.Text("Sales:Q", format=",.0f"))), max(170, 48 * len(d)))
            else:
                d = d[d["Sales"] > 0].copy()
                d["Label"] = [f"{n} ({v / d['Sales'].sum():.0%})" for n, v in zip(d["Name"], d["Sales"])]
                ring = alt.Chart(d).mark_arc(innerRadius=95, outerRadius=130, cornerRadius=8, padAngle=0.025).encode(
                    theta="Sales:Q", order=alt.Order("Sales:Q", sort="descending"), tooltip=tips,
                    opacity=alt.condition(hover, alt.value(1), alt.value(0.4)),
                    color=alt.Color("Label:N", sort=None, legend=alt.Legend(title=None, labelFontSize=13, symbolType="circle"),
                                    scale=alt.Scale(range=["#1A7F54", "#3B82F6", "#8B5CF6", "#F59E0B", "#EC4899", "#14B8A6"]))).add_params(hover)
                total = alt.Chart(pd.DataFrame({"T": [f"{d['Sales'].sum():,.0f}"]})).mark_text(fontSize=26, fontWeight=600).encode(text="T:N")
                draw(alt.layer(ring, total), 320)
            if len(d):
                st.caption(f"{d['Name'].iloc[0]} is first with {d['Sales'].iloc[0]:,.0f}.")
        elif kind == "Histogram":
            st.subheader("How big are the sales?")
            d = pd.DataFrame({"Sales": data["_value"]})
            draw(alt.Chart(d).mark_bar(color=up, cornerRadiusTopLeft=6, cornerRadiusTopRight=6, binSpacing=4).encode(
                x=alt.X("Sales:Q", bin=alt.Bin(maxbins=16), title="Sale amount"), y=alt.Y("count()", title="Number of sales"), tooltip=["count()"]))
            st.caption("Taller bars mean more sales of that size.")
        else:
            st.subheader(f"{kind}: {column}")
            d = pd.DataFrame({"Name": data[column].astype(str), "Sales": data["_value"], "Date": data["_date"]})
            if kind == "Box plot":
                draw(alt.Chart(d).mark_boxplot(color="#1A7F54", size=34, opacity=0.8).encode(x=alt.X("Name:N", title=None, axis=alt.Axis(labelAngle=0)), y=money))
                st.caption("The line inside each box is the middle sale.")
            else:
                draw(alt.Chart(d).mark_circle(size=110).encode(x=alt.X("Date:T", title=None), y=money, tooltip=tips,
                     color=alt.Color("Name:N", title=None), opacity=alt.condition(hover, alt.value(0.85), alt.value(0.15))).add_params(hover))
                st.caption("Each dot is one sale. Point at one to highlight its group.")


def change_chart(table, group):
    d = table.reset_index()
    d = d.rename(columns={d.columns[0]: "Name"})[["Name", "Change"]]
    low, high = min(0, d["Change"].min()) * 1.3, max(0, d["Change"].max()) * 1.3
    base = alt.Chart(d).encode(y=alt.Y("Name:N", sort=None, title=None, axis=alt.Axis(minExtent=90)),
                               x=alt.X("Change:Q", axis=None, scale=alt.Scale(domain=[low, high or 1])))
    text = base.mark_text(fontSize=13, fontWeight="bold").encode(text=alt.Text("Change:Q", format="+,.0f"))
    with st.container(border=True):
        st.subheader(f"Change by {group}")
        draw(alt.layer(base.mark_bar(size=24).encode(color=alt.condition("datum.Change < 0", alt.value("#E5462A"), alt.value("#1A7F54"))),
                       text.transform_filter("datum.Change >= 0").mark_text(align="left", dx=6, fontWeight="bold"),
                       text.transform_filter("datum.Change < 0").mark_text(align="right", dx=-6, fontWeight="bold")), max(160, 46 * len(d)))
        st.caption("Orange means sales fell. Green means sales grew.")


def show_facts(data):
    for tone, sentence in core.summary(data, small[:2]):
        st.markdown(f'<div class="fact {tone}">{escape(sentence)}</div>', unsafe_allow_html=True)


if page == "Auto dashboard":
    title("Overview", "What is inside your file.", "")
    numbers, categories, days, found = extra.describe(df)
    stats = [("Rows", len(df)), ("Columns", len(df.columns)), ("Empty cells", int(df.isna().sum().sum())), ("Repeated rows", int(df.duplicated().sum()))]
    st.markdown('<div class="kpis">' + "".join(f'<div class="kpi"><span>{n}</span><b>{v:,}</b></div>' for n, v in stats) + "</div>", unsafe_allow_html=True)
    st.subheader("Key findings")
    st.markdown('<div class="facts">' + "".join(f'<div class="fact">{escape(t)}</div>' for t in found[1:]) + "</div>", unsafe_allow_html=True)
    pictures = [(f"How many in each {n}", c.head(12)) for n, c in list(categories.items())[:4]]
    pictures += [(f"Spread of {n}", pd.cut(v, min(10, max(1, v.nunique()))).value_counts(sort=False)) for n, v in list(numbers.items())[:4]]
    pictures += [(f"Rows per month ({n})", d.dt.strftime("%Y-%m").value_counts().sort_index()) for n, d in list(days.items())[:1]]
    cells = st.columns(2)
    for number, (name, counts) in enumerate(pictures):
        data = pd.DataFrame({"Name": [str(x) for x in counts.index], "Count": counts.values})
        with cells[number % 2].container(border=True):
            st.markdown(f"**{name}**")
            draw(alt.Chart(data).mark_bar(color=fade(0, 0, 1, 0, "#1A7F54", "#5BD6A0"), cornerRadiusTopLeft=8, cornerRadiusTopRight=8).encode(x=alt.X("Name:N", sort=None, title=None), y=alt.Y("Count:Q", title=None), tooltip=["Name", "Count"]), 240)

elif page == "Home":
    title("Dashboard", "A quick picture of your sales.", "Use the filters to look at one part.")
    view = good
    a, b = st.columns(2)
    if small:
        by = a.selectbox("Filter by", small)
        picked = a.multiselect("Show only (empty means all)", sorted(view[by].dropna().astype(str).unique()))
        if picked:
            view = view[view[by].astype(str).isin(picked)]
    low, high = good["_date"].min().date(), good["_date"].max().date()
    days = b.date_input("Dates", (low, high), low, high)
    if len(days) == 2:
        view = view[view["_date"].dt.date.between(*days)]
    if view.empty:
        st.info("No sales match these filters.")
        st.stop()
    monthly_sales = view.groupby("_month")["_value"].sum()
    cards = [("Total sales", f"{view['_value'].sum():,.0f}"), (f"Sales in {core.month_name(monthly_sales.index[-1])}", f"{monthly_sales.iloc[-1]:,.0f}"),
             ("Number of sales", f"{len(view):,}"), ("Average sale", f"{view['_value'].mean():,.0f}")]
    st.markdown('<div class="kpis">' + "".join(f'<div class="kpi"><span>{n}</span><b>{v}</b></div>' for n, v in cards) + "</div>", unsafe_allow_html=True)
    score, found = core.health(df, date, value, dayfirst, {f["Row"] - 1 for f in tools.mistakes(df, dayfirst)})
    detail = ", ".join(f"{n} {what}" for what, n in found.items()) or "No known problems."
    st.markdown(f'<div class="health"><b>{score}</b><div><strong>Rows with no known problem (%)</strong><br>{escape(detail)}<div class="meter"><i style="width:{score}%"></i></div></div></div>', unsafe_allow_html=True)
    st.subheader("What this means")
    if skipped:
        st.caption(f"{skipped} rows are not counted because the date or money is missing or unreadable.")
    target = st.number_input("Monthly sales target (0 means off)", min_value=0, value=st.session_state.get("target", 0), step=1000)
    st.session_state["target"] = target
    if target:
        latest, month = monthly_sales.iloc[-1], core.month_name(monthly_sales.index[-1])
        if latest < target:
            alert = f"{month} is {target - latest:,.0f} below your target of {target:,.0f}."
            st.error(f"Alert: {alert}")
            if st.button("Email this alert", disabled=st.session_state.get("emailed") == alert):
                try:
                    extra.send_email(st.secrets, "Sales alert", alert)
                    st.session_state["emailed"] = alert
                    st.success("Email sent.")
                except Exception:
                    st.error("Email not sent. Check the email settings in secrets.")
        else:
            st.success(f"{month} reached your target.")
    show_facts(view)
    chart("Line by month", view)
    for group in small[:2]:
        chart("Bar", view, group)

elif page == "Find mistakes":
    title("Find mistakes", "Values that look wrong, and why.", "Tick the ones to fix, type the right value, then apply.")
    found = tools.mistakes(df, dayfirst)
    if not found:
        st.success("No suspicious values found. This does not prove the file is perfect.")
    else:
        edited = st.data_editor(pd.DataFrame(found), hide_index=True, width="stretch", disabled=["Row", "Column", "Value", "Why"], key=f"mistakes_{len(steps)}")
        chosen = edited[edited["Fix"] & (edited["New value"].astype(str).str.strip() != "")]
        if st.button(f"Apply {len(chosen)} fixes", type="primary", disabled=chosen.empty):
            cells = [[int(row["Row"]) - 1, row["Column"], str(row["New value"]).strip()] for _, row in chosen.iterrows()]
            run((f"Fixed {len(cells)} values", {"do": "set", "cells": cells}))
        st.download_button("Download this list", edited.to_csv(index=False).encode("utf-8-sig"), "mistakes.csv")
        if len(steps) > 1 and st.button("Undo last change"):
            steps.pop()
            st.rerun()
        st.download_button("Download fixed file", df.to_csv(index=False), "fixed.csv")

elif page == "Check data":
    title("Check data", "Shows what is inside your file.", "Look for empty cells and repeats.")
    a, b, c = st.columns(3)
    a.metric("Rows", len(df))
    b.metric("Empty cells", int(df.isna().sum().sum()))
    c.metric("Repeated rows", int(df.duplicated().sum()))
    st.dataframe(core.profile(df), hide_index=True)
    st.subheader("Preview")
    st.dataframe(df.head(100))
    if ready:
        st.subheader("Number summary")
        st.dataframe(good["_value"].describe().rename("Money"))

elif page == "Clean data":
    title("Clean data", "Fixes mistakes. Your original file is never changed.", "Go from top to bottom. Use Undo if needed.")
    match = {"do": "standardise", "date": str(date), "value": str(value), "dayfirst": dayfirst}
    st.write("**One click:** fixes spelling, dates and money. Repeated rows are kept until you check them in step 3.")
    if st.button("Clean automatically", disabled=not ready):
        run(("Fixed spelling", {"do": "tidy"}), ("Made dates and numbers match", match))
    with st.expander("Use a saved recipe on a new file"):
        saved = st.file_uploader("Recipe file", type=["json"], key="recipe")
        if saved and st.button("Run this recipe"):
            try:
                ops = json.loads(saved.getvalue())
                trial = df
                for op in ops:
                    trial = core.apply(trial, op)
            except Exception:
                st.error("This recipe does not fit this file. Check the column names.")
            else:
                run(*[(f"Recipe: {op['do']}", op) for op in ops])
    with st.container(border=True):
        st.subheader("1. Spelling")
        if st.button("Fix spaces and capital letters"):
            run(("Fixed spelling", {"do": "tidy"}))
    with st.container(border=True):
        st.subheader("2. Dates and money")
        if st.button("Make dates and numbers match", disabled=not ready):
            run(("Made dates and numbers match", match))
    with st.container(border=True):
        st.subheader("3. Repeats")
        repeats = df[df.duplicated(keep=False)]
        if len(repeats):
            st.dataframe(repeats)
            if st.button("Remove repeated rows"):
                run(("Removed repeated rows", {"do": "repeats"}))
        else:
            st.success("No repeated rows.")
    with st.container(border=True):
        st.subheader("4. Empty cells (optional)")
        empty = [c for c in df.columns if df[c].isna().any() and df[c].notna().any() and c not in (date, value)]
        if empty:
            col = st.selectbox("Column", empty)
            method = st.selectbox("Fill with", ["The word Unknown", "Most common value", "Middle value (median)"])
            if st.button("Fill empty cells"):
                if method.startswith("Middle") and core.to_number(df[col]).isna().all():
                    st.error("This column has no numbers.")
                elif method == "The word Unknown" and core.to_number(df[col]).notna().mean() > 0.5:
                    st.error("This column has numbers. Choose another way or leave it empty.")
                else:
                    run((f"Filled {col}", {"do": "fill", "column": col, "method": method}))
        else:
            st.success("Nothing to fill.")
    with st.expander("5. Rename or remove a column"):
        col = st.selectbox("Which column?", df.columns)
        new = st.text_input("New name").strip()
        if st.button("Rename") and new and new not in df.columns:
            run((f"Renamed {col} to {new}", {"do": "rename", "column": col, "new": new}))
        if st.button("Remove this column"):
            run((f"Removed {col}", {"do": "remove", "column": col}))
    st.subheader("History")
    for number, (label, *_) in enumerate(steps, 1):
        st.write(f"{number}. {label}")
    if st.button("Undo last step", disabled=len(steps) == 1):
        steps.pop()
        st.rerun()
    st.download_button("Save cleaning recipe", json.dumps([op for *_, op in steps[1:] if op["do"] != "set"]), "recipe.json", disabled=len(steps) == 1)
    st.download_button("Download clean data", df.to_csv(index=False), "clean_data.csv")

elif page == "Charts":
    title("Charts", "Shows your data as pictures.", "Choose a chart and a column.")
    kinds = ["Line by month", "Bar", "Pie", "Histogram", "Box plot", "Scatter"] if small else ["Line by month", "Histogram"]
    kind = st.selectbox("Chart", kinds)
    column = st.selectbox("Group by", small) if kind in ("Bar", "Pie", "Box plot", "Scatter") else None
    chart(kind, good, column)

elif page == "Find problems":
    title("Find problems", "Compares two months and shows where sales changed.", "Choose the old month, then the new month.")
    months = list(totals.index)
    if len(months) < 2 or not groups:
        st.info("You need two months of data and a column such as Region.")
        st.stop()
    if df.duplicated().any() or not core.tidy_text(df).equals(df):
        st.warning("Clean your data first. Results may be wrong.")
    a, b = st.columns(2)
    before = a.selectbox("Old month", months, len(months) - 2)
    after = b.selectbox("New month", months, len(months) - 1)
    if before == after:
        st.stop()
    good, note = core.fair(good, before, after)
    if note:
        st.info(note)
    totals = good.groupby("_month")["_value"].sum().reindex(totals.index, fill_value=0)
    cards, details = "", []
    for group in st.multiselect("Look at", groups, small[:3]):
        table = core.compare(good, group, before, after)
        known = table[table.index != "Unknown"]
        if known.empty or known["Change"].iloc[0] >= 0:
            continue
        cards += f'<div class="card">{escape(str(group))}<br><strong>{escape(str(known.index[0]))}</strong><b>{known["Change"].iloc[0]:,.0f}</b>biggest fall</div>'
        details.append((group, table))
    st.markdown(f'<div class="board"><div class="question">Sales change, {before} to {after}<b>{totals[after] - totals[before]:+,.0f}</b>This shows where, not why.</div><div class="cards">{cards}</div></div>', unsafe_allow_html=True)
    for group, table in details:
        change_chart(table, group)
        with st.expander(f"Proof: {group}"):
            st.dataframe(table)
            name = table[table.index != "Unknown"].index[0]
            st.caption(f"Rows for {name}")
            rows = good[good["_month"].isin([before, after]) & (good[group].astype(object).fillna("Unknown").astype(str) == name)]
            st.dataframe(rows[list(df.columns)])
    odd = core.unusual(good)
    st.subheader(f"Unusual sales: {len(odd)}")
    if len(odd):
        st.caption("Much higher or lower than usual. Please check them. They may be correct.")
        st.dataframe(odd[list(df.columns)])

elif page == "Customers":
    title("Customers", "Finds customers who may have stopped buying.", "Choose the customer column.")
    if not groups:
        st.info("Your file needs a customer column.")
        st.stop()
    customer = st.selectbox("Customer column", groups, next((i for i, c in enumerate(groups) if "customer" in c.lower() or "client" in c.lower()), 0))
    quiet = extra.quiet_customers(good, customer)
    st.caption("A customer is listed after being quiet for over twice their usual time (needs 3 purchase days). It is a warning, not a certainty.")
    if quiet.empty:
        st.success("No customer looks unusually quiet.")
    else:
        st.dataframe(quiet, hide_index=True)
        st.download_button("Download list", quiet.to_csv(index=False).encode("utf-8-sig"), "quiet_customers.csv")

elif page == "Ask AI":
    title("Ask AI", "Answers questions about your sales.", "Type a question and press Enter.")
    try:
        key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        st.error("Ask AI is not set up yet. The app owner must add the key in Streamlit secrets.")
        st.stop()
    used = st.session_state.get("asked", 0)
    read_rows = len(df) <= 1000 and st.checkbox("Let the AI read all rows", value=True)
    st.caption("Your question and file facts go to Google. Use test data only. AI can make mistakes.")
    stamp = (ids, len(steps))
    if st.session_state.get("chat_stamp") != stamp:
        st.session_state.update(chat_stamp=stamp, chat=[])
    chat = st.session_state["chat"]
    for who, text in chat:
        st.chat_message(who).write(text)
    question = st.chat_input("Ask a question and press Enter", disabled=used >= 10)
    if question:
        st.chat_message("user").write(question)
        summary_text = core.facts(good, small[:4]) if ready else "\n".join(extra.describe(df)[3])
        data = summary_text + "\n" + core.matching_rows(df, question)
        if read_rows:
            data += "\nAll rows:\n" + df.to_csv(index=False)
        st.session_state["asked"] = used + 1
        try:
            with st.spinner("Thinking..."):
                answer = core.ask_ai(key, question, data)
            chat += [("user", question), ("assistant", answer)]
            st.chat_message("assistant").write(answer)
        except RuntimeError as error:
            st.error(str(error))

elif page == "Forecast":
    title("Forecast", "Guesses the next month from past months.", "Use it only as a rough idea.")
    result = core.forecast(good)
    if not result:
        st.info("You need at least 3 finished months of data.")
        st.stop()
    month, guess_value, low, high, method = result
    st.metric(f"Rough guess for {core.month_name(month)}", f"{guess_value:,.0f}")
    st.write(f"Likely somewhere around {low:,.0f} to {high:,.0f}. This is not a guarantee.")
    st.caption(method)
    st.bar_chart(totals)


else:
    title("Report", "Saves your results.", "Download Excel, or open the web report and print it to PDF.")
    monthly_table = totals.reset_index()
    monthly_table.columns = ["Month", "Sales"]
    sheets = {"Monthly sales": monthly_table}
    for group in small[:3]:
        sheets[f"Group {len(sheets)}"] = good.groupby(group)["_value"].sum().reset_index().rename(columns={"_value": "Sales"})
    note = f"Total sales: {good['_value'].sum():,.0f}. Rows not counted: {skipped}."
    st.write(note)
    facts = core.summary(good, small[:2])
    show_facts(good)
    for table in sheets.values():
        st.dataframe(table, hide_index=True)
    html = f"<meta charset='utf-8'><style>body{{font-family:Arial;margin:40px}}table{{border-collapse:collapse;margin:20px 0}}td,th{{padding:6px 14px}}</style><h1>Sales report</h1><p>{escape(names)}. {note}</p><ul>" + "".join(f"<li>{escape(t)}</li>" for _, t in facts) + "</ul>" + "".join(t.to_html(index=False) for t in sheets.values())
    st.download_button("Download PDF report", core.pdf_report("Sales report", [names, note] + [t for _, t in facts], sheets), "report.pdf", "application/pdf")
    a, b = st.columns(2)
    a.download_button("Download Excel report", core.excel_report(sheets), "report.xlsx")
    b.download_button("Download web report", html, "report.html")

with st.sidebar.expander("What do these words mean?"):
    st.markdown(WORDS)
st.markdown("""
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)