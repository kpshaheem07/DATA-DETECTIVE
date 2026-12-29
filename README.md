# Data Detective

Check, clean, chart and understand sales files. Includes file converters and an AI question page.

## Run

On Windows, double-click `start.bat` (Python must be installed). Or:

    py -m pip install -r requirements.txt
    py -m streamlit run app.py

## Secrets (never upload this file)

`.streamlit/secrets.toml`, or the app's Settings > Secrets online:

    GEMINI_API_KEY = "your-key"
    APP_PASSWORD = "a-long-password"

## Test

    py -m pytest

Use `test_sales.csv`. After cleaning: October 195,700 and November 177,700.

## Not included

Automatic monitoring, self sign-up, machine learning models, full Arabic translation, Arabic PDF text.

## Optional secrets

    EMAIL_FROM = "you@gmail.com"
    EMAIL_PASSWORD = "gmail-app-password"
    ALERT_TO = "who@example.com"

    [users]
    sara = "a-long-password"

Keep `[users]` at the end of the file.
