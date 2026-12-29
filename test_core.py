import core


def test_sample_answers():
    with open("sample_sales.csv", "rb") as f:
        df = core.load(f, "sample_sales.csv")
    assert df.duplicated().sum() == 3
    df = core.tidy_text(df).drop_duplicates()
    good, skipped = core.monthly(df, "Date", "Amount")
    assert skipped == 0
    assert good.groupby("_month")["_value"].sum().to_dict() == {"2026-10": 100000, "2026-11": 88000}
    table = core.compare(good, "Region", "2026-10", "2026-11")
    assert table["Change"].to_dict() == {"North": -8000, "South": -4000}


def test_tricky_data():
    import pandas as pd
    assert core.to_number(pd.Series(["1.234,50", "12,5", "AED 500", "(200)"])).tolist() == [1234.5, 12.5, 500, -200]
    assert core.to_number(pd.Series(["1,234.50", "5,900"])).tolist() == [1234.5, 5900]
    assert core.to_date(pd.Series(["25/11/2026", "11/25/2026", "11/05/2026"])).notna().tolist() == [True, True, False]
    assert core.tidy_text(pd.DataFrame({"Code": ["ab1", "AB1", "AB1"]})).Code.tolist() == ["ab1", "AB1", "AB1"]
    bad = pd.DataFrame({"Date": ["2062-01-01", "2026-01-01"], "Amount": [10, -5]})
    assert core.health(bad, "Date", "Amount", suspects={0, 1})[0] == 0
