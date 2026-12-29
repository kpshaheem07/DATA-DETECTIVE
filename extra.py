"""Saved projects, email alerts, quiet customers and Arabic labels."""
import io
import json
import smtplib
from email.message import EmailMessage

import pandas as pd

import core


def save_project(steps):
    return json.dumps({"data": steps[0][1].to_csv(index=False), "steps": [[label, op] for label, _, op in steps[1:]]})


def open_project(data):
    project = json.loads(data)
    df = core.load(io.BytesIO(project["data"].encode("utf-8")), "project.csv")
    steps = [("Original file", df, None)]
    for label, op in project["steps"]:
        df = core.apply(df, op)
        steps.append((label, df, op))
    return steps


def send_email(secrets, subject, text):
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = secrets["EMAIL_FROM"], secrets["ALERT_TO"], subject
    message.set_content(text)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(secrets["EMAIL_FROM"], secrets["EMAIL_PASSWORD"])
        server.send_message(message)


def quiet_customers(good, customer):
    """Customers silent for more than twice their usual gap. A simple rule, not a certain prediction."""
    today, rows = good["_date"].max(), []
    for name, part in good.dropna(subset=[customer]).groupby(customer):
        days = part["_date"].dt.normalize().drop_duplicates().sort_values()
        if len(days) < 3:
            continue
        usual, quiet = days.diff().dt.days.median(), (today - days.iloc[-1]).days
        if quiet > 2 * usual:
            rows.append({"Customer": name, "Last purchase": days.iloc[-1].date(), "Usually buys every (days)": int(usual),
                         "Days quiet": quiet, "Total spent": part["_value"].sum()})
    return pd.DataFrame(rows)


ARABIC = {"Auto dashboard": "لوحة تلقائية", "Home": "الرئيسية", "Dashboard": "لوحة المعلومات", "Welcome": "مرحباً", "Check data": "فحص البيانات",
          "Clean data": "تنظيف البيانات", "Charts": "الرسوم البيانية", "Find problems": "اكتشاف المشاكل",
          "Forecast": "التوقعات", "Customers": "العملاء", "Ask AI": "اسأل الذكاء الاصطناعي", "Report": "التقرير",
          "Convert files": "تحويل الملفات", "Sign in": "تسجيل الدخول"}


def describe(df):
    """Works with any table: finds number, group and date columns and says what they show."""
    numbers, groups, dates, facts = {}, {}, {}, [f"Your file has {len(df):,} rows and {len(df.columns)} columns."]
    for col in df.columns:
        filled = df[col].dropna()
        if filled.empty:
            continue
        number = core.to_number(filled)
        words = str(col).lower().replace("_", " ").split()
        if number.notna().mean() >= 0.9:
            if not ({"id", "no", "number", "phone", "code"} & set(words)):
                numbers[col] = number.dropna()
                facts.append(f"{col}: average {number.mean():,.1f}, lowest {number.min():,.1f}, highest {number.max():,.1f}.")
            continue
        if any(w in str(col).lower() for w in ("date", "day", "joined")):
            when = core.to_date(filled)
            if when.notna().mean() >= 0.9:
                dates[col] = when.dropna()
                facts.append(f"{col}: from {when.min():%d %b %Y} to {when.max():%d %b %Y}.")
                continue
        counts = filled.astype(str).value_counts()
        if 1 < len(counts) <= 20:
            groups[col] = counts
            facts.append(f"{col}: most common is {counts.index[0]} ({counts.iloc[0] / len(filled):.0%}).")
    return numbers, groups, dates, facts
