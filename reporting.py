import pandas as pd
import smtplib
import requests
import json
import time
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import pg8000
from config import TICKERS, EMAIL_USER, EMAIL_PASS
from config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER


tickers = TICKERS


def get_db_connection():
    """Create and return a PostgreSQL database connection"""
    return pg8000.connect(
        host=DB_HOST,
        port=int(DB_PORT),
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )


def get_prev_trading_week():
    """
    Helper function to pull the previous Mon-Fri stock data using Sat as
    end time to account for moving time differences
    """

    today = datetime.now().date()
    days_since_monday = today.weekday()
    if days_since_monday < 5:
        start_date = today - timedelta(days=days_since_monday + 7)
    else:
        start_date = today - timedelta(days=days_since_monday)
    end_date = start_date + timedelta(days=5)
    return start_date, end_date


def pull_trading_week_data(ticker, min_days=4, limit=5):
    """
    Pull previous trading week's data from database and load into DataFrame.

    Args:
        ticker (str): Stock market company symbol
        min_days (int): Minimum number of viable days to return data
        limit (int): SQL query limit to prevent extra days from being returned

    Returns:
        pd.DataFrame or None: DataFrame with trading data, or None if
        insufficient data
    """

    start_date, end_date = get_prev_trading_week()
    query = """SELECT * FROM stock_data
               WHERE symbol = %s AND date >= %s AND date < %s
               ORDER BY date DESC
               LIMIT %s"""
    try:
        with get_db_connection() as conn:
            df = pd.read_sql_query(query, conn,
                                   params=[ticker, start_date,
                                           end_date, limit])
    except pg8000.DatabaseError:
        return None
    if df.empty or len(df) < min_days:
        return None
    return df


def calculate_weekly_return_pct(df):
    """
    Calculate weekly return percentage for given data

    Args:
        df (pd.DataFrame): Dataframe with weekly trading data
        (OHLCV) of single stock ticker

    Returns:
        tuple (np.float64, str): Calculated weekly return pct, stock symbol
    """

    df_sorted = df.sort_values('date')
    week_open = df_sorted.open.iloc[0]
    week_close = df_sorted.close.iloc[-1]
    weekly_return_pct = round((week_close - week_open) / week_open * 100, 2)
    return (weekly_return_pct, df.symbol.iloc[0])


def calculate_weekly_ranges(df):
    """
    Calculate weekly range percentage for given data

    Args:
        df (pd.DataFrame): Dataframe with weekly trading data
        (OHLCV) of single stock ticker

    Returns:
        tuple (np.float64, str): Calculated weekly range pct, stock symbol
    """

    df_sorted = df.sort_values('date')
    week_open = df_sorted.open.iloc[0]
    week_high = df_sorted.high.max()
    week_low = df_sorted.low.min()
    weekly_range = round((week_high - week_low) / week_open * 100, 2)
    return (weekly_range, df_sorted.symbol.iloc[0])


def generate_weekly_report(tickers):
    """
    Combine several unit functions in a for loop to produce a
    list of aggregate metrics for several stock tickers

    Args:
        tickers (list): List of string values representing stock market ticker
        symbols

    Returns:
        weekly_data (tuple): Tuple consisting of weekly return pct (float),
        weekly range pct (float) and stock ticker symbol (str)
    """

    weekly_data = []
    for ticker in tickers:
        df = pull_trading_week_data(ticker)
        if df is None:
            continue
        weekly_return = calculate_weekly_return_pct(df)
        weekly_range = calculate_weekly_ranges(df)
        weekly_data.append((weekly_return[0], weekly_range[0],
                            weekly_range[1]))
    if not weekly_data:
        return None
    weekly_data.sort(key=lambda x: x[-1])
    return weekly_data


def pull_monthly_chart_data(ticker, days_back=30, min_days=15):
    """
    Pull previous month of trading data from database and load into DataFrame.

    Args:
        ticker (str): Stock market company symbol
        days_back (int): Days back to pull data from, results in 20-23 days
        min_days (int): Minimum amount of days for successful data load

    Returns:
        pd.DataFrame or None: DataFrame with trading data,
        or None if insufficient data
    """

    start_date, end_date = get_prev_trading_week()
    start_date = end_date - timedelta(days=days_back)
    query = """SELECT * FROM stock_data
               WHERE symbol = %s AND date >= %s AND date < %s
               ORDER BY date"""
    try:
        with get_db_connection() as conn:
            df = pd.read_sql_query(query, conn,
                                   params=[ticker, start_date,
                                           end_date])
    except pg8000.DatabaseError:
        return None
    if df.empty or len(df) < min_days:
        return None
    return df


def download_chart_image(url):
    """Download chart image from QuickChart with debugging"""
    try:
        print(f"Downloading chart from: {url}")
        response = requests.get(url, timeout=30)
        print(f"Response status: {response.status_code}")
        print(f"Response headers: {response.headers}")

        if response.status_code == 200:
            print(f"Image size: {len(response.content)} bytes")
            return response.content
        else:
            print(f"Failed to download: {response.status_code}")
            return None
    except Exception as e:
        print(f"Error downloading chart: {e}")
        return None


def create_quickchart_url(df, ticker):
    """
    Restructure pd.Dataframe in preparation for chart production using
    QuickChart.IO API

    Args:
        df (pd.DataFrame): Dataframe with month's worth of trading data,
        (OHLCV) of single stock ticker
        ticker: String representing a single stock ticker symbol

    Returns:
        url (str): URL for chart production
    """

    chart_data = []
    for _, row in df.iterrows():
        # Convert to JavaScript timestamp (milliseconds since epoch)
        if hasattr(row['date'], 'timestamp'):
            timestamp = int(row['date'].timestamp() * 1000)
        else:
            # Fallback if date is string
            date_obj = pd.to_datetime(row['date'])
            timestamp = int(date_obj.timestamp() * 1000)

        data_point = {
            "x": timestamp,  # JavaScript timestamp
            "o": float(row['open']),
            "h": float(row['high']),
            "l": float(row['low']),
            "c": float(row['close'])
        }
        chart_data.append(data_point)

    chart_config = {
        "type": "candlestick",
        "data": {
            "datasets": [{
                "label": ticker,
                "data": chart_data
            }]
        },
        "options": {
            "title": {
                "display": True,
                "text": f"{ticker} - Weekly Chart"
            }
        }
    }
    from urllib.parse import quote
    config_str = quote(json.dumps(chart_config))
    url = f'https://quickchart.io/chart?version=3&c={config_str}'
    return url


def build_html_body(weekly_data):
    """
    Generate HTML template for weekly email report

    Args:
        weekly_data (tuple): Derived metrics from weekly data including
        weekly_return_pct, weekly_range_pct, and stock tick symbol

    Returns:
        html (str): Formatted string with html labels for parsing in email
        body
    """

    start_date, end_date = get_prev_trading_week()
    end_date = end_date - timedelta(days=1)
    start_date_str = datetime.strftime(start_date, '%b. %d')
    end_date_str = datetime.strftime(end_date, '%b. %d, %Y')

    html = f"""
    <html>
    <head></head>
    <body>
        <h2>Weekly Market Report: {start_date_str} - {end_date_str}</h2>
        <h3>Performance Summary:</h3>
        <ul>
    """
    for return_pct, range_pct, symbol in weekly_data:
        html += (f"<li><strong>{symbol}:</strong> "
                 f"{return_pct}% Range: {range_pct}%</li>\n")
    html += "</ul><h3>Charts: See Attachments</h3>"
    html += "</body></html>"
    return html


def send_report_email():
    """
    Use everything together to generate a weekly report with
    derived metrics cand candlestick charts for each ticker
    """

    tickers = TICKERS
    weekly_data = generate_weekly_report(tickers)

    if weekly_data is None:
        subject = "No Weekly Report Data"
        html_body = "No data available this week"
    else:
        weekly_data.sort()
        best = weekly_data[-1]
        worst = weekly_data[0]
        subject = ("Weekly Market Report - Best: "
                   f"{best[-1]}: {best[0]}% | Worst: "
                   f"{worst[-1]}: {worst[0]}%")
    recipient = EMAIL_USER

    tickers.sort()
    weekly_data.sort(key=lambda x: x[-1])

    html_body = build_html_body(weekly_data)

    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = EMAIL_USER
    msg['To'] = recipient
    msg.attach(MIMEText(html_body, 'html'))

    for ticker in tickers:
        df = pull_monthly_chart_data(ticker)
        if df is not None:
            url = create_quickchart_url(df, ticker)
            image_data = download_chart_image(url)
            if image_data:
                img = MIMEImage(image_data)
                img.add_header('Content-Disposition',
                               f'attachment; filename="{ticker}_chart.png"')
                msg.attach(img)
                time.sleep(1)

    with smtplib.SMTP('smtp.gmail.com', 587) as server:
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASS)
        server.send_message(msg)
