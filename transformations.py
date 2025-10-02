import pandas as pd
import numpy as np
from utils import get_previous_closes, get_prev_close


def transform_prelim_data(df, ticker, rolling_window=5):
    '''Function that that takes a raw dataframe for one stock ticker's
       historical data and transforms it into a clean dataframe ready
       for concatenation and upload to database'''

    # Select desired columns and rename them to reflect data
    df = df[['v', 'o', 'c', 'h', 'l', 't']].rename(columns={
        'v': 'volume',
        'o': 'open',
        'c': 'close',
        'h': 'high',
        'l': 'low',
        't': 'date'
    })
    df['symbol'] = ticker

    # Transform column type
    df['date'] = pd.to_datetime(df['date'], unit='ms')

    # Add derived metrics
    df['volatility'] = round((df.high - df.low) / df.close * 100, 2)
    df['rolling_avg'] = df.close.rolling(rolling_window).mean()
    df['daily_pct_change'] = round(df.close.pct_change() * 100, 2)
    return df


def transform_daily_data(df, ticker, date, rolling_window=5):
    '''Function that takes a daily 'stock data' raw dataframe from json
       and transforms it into a clean dataframe for concatenation and
       upload to database'''

    # Transpose dataframe then drop and rename required columns
    df = df.T
    df = df.drop(columns=['status', 'afterHours', 'preMarket'],
                 errors='ignore')
    df = df.rename(columns={"from": "date"})
    req_cols = ['date', 'symbol', 'open', 'high', 'low', 'close', 'volume']
    df = df[req_cols]

    # Convert columns to proper column types
    df['date'] = pd.to_datetime(df['date'])
    numeric_cols = ['open', 'high', 'low', 'close', 'volume']
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric)

    # Add derived metrics (volatility, daily_perc_change, rolling_avg)
    # Use helper functions for database querying
    df['volatility'] = round((df.high - df.low) / df.close * 100, 2)
    current_close = df.close.iloc[0]
    prev_closes = get_previous_closes(ticker, date, limit=rolling_window-1)
    if prev_closes and len(prev_closes) == rolling_window-1:
        all_closes = prev_closes + [current_close]
        df['rolling_avg'] = np.mean(all_closes)
    else:
        df['rolling_avg'] = np.nan
    last_close = get_prev_close(ticker, date)
    if last_close:
        df['daily_pct_change'] = round((current_close - last_close) /
                                       last_close * 100, 2)
    else:
        df['daily_pct_change'] = np.nan
    return df
