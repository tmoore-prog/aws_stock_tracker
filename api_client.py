from datetime import datetime, timedelta
from config import POLYGON_API_KEY, API_BASE_URL
import requests
from requests.exceptions import RequestException
import time


def get_prelim_data(ticker, days_back=100):
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days_back)
    end_date_str = end_date.strftime('%Y-%m-%d')
    start_date_str = start_date.strftime('%Y-%m-%d')
    url = (f"{API_BASE_URL}/v2/aggs/ticker/"
           f"{ticker}/range/1/day/{start_date_str}/{end_date_str}")
    params = {
        'adjusted': 'true',
        'sort': 'asc',
        'limit': min(days_back * 2, 5000),
        'apiKey': POLYGON_API_KEY
    }
    return _make_request_with_retry(url, params)


def get_daily_data(ticker, date):
    url = f"{API_BASE_URL}/v1/open-close/{ticker}/{date}"
    params = {
        'adjusted': 'true',
        'apiKey': POLYGON_API_KEY
    }
    return _make_request_with_retry(url, params)


def _make_request_with_retry(url, params, max_retries=3):
    for attempt in range(max_retries):
        try:
            res = requests.get(url, params=params, timeout=10)
            if res.status_code == 200:
                return res.json()
            elif res.status_code == 429:
                print("Rate limited. Waiting...")
                time.sleep(60)
            elif res.status_code >= 500:
                print(f"Server error: {res.status_code}, retrying...")
                time.sleep(5)
            else:
                print(f"Client error: {res.status_code}. Not retrying.")
                break
        except RequestException as e:
            print(f"Request failed: {e}, attempt {attempt + 1}")
            time.sleep(5)
    return None
