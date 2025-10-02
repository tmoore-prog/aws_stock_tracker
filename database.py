from config import DB_PORT, DB_HOST
from config import DB_NAME, DB_PASSWORD, DB_USER
from api_client import get_prelim_data, get_daily_data
from transformations import transform_prelim_data, transform_daily_data
from datetime import datetime
import pg8000
import pandas as pd
import time
import sqlalchemy


def get_db_connection():
    """Create and return a PostgreSQL database connection"""
    from config import DB_PORT, DB_HOST, DB_NAME, DB_PASSWORD, DB_USER
    return pg8000.connect(
        host=DB_HOST,
        port=int(DB_PORT),
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )


def check_db_status():
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT EXISTS (
                               SELECT FROM information_schema.tables
                               WHERE table_name = 'stock_data'
                    )
                """)

                if not cursor.fetchone()[0]:
                    return "no_table"

                cursor.execute("SELECT MAX(date) FROM stock_data")
                result = cursor.fetchone()
                if not result or result[0] is None:
                    return "empty_database"

                last_date = result[0]
                if hasattr(last_date, 'date'):
                    last_date = last_date.date()

                days_diff = (datetime.now().date() - last_date).days
                return "stale_data" if days_diff >= 7 else "current_data"

    except pg8000.Error as e:
        print(f"Database error: {e}")
        return "corrupted_database"
    except Exception as e:
        print(f"Connection error: {e}")
        return "no_databse"


def drop_db_table():
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS stock_data")
            conn.commit()


def create_table():
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute('''
                        CREATE TABLE IF NOT EXISTS stock_data (
                        date TIMESTAMP NOT NULL,
                        symbol VARCHAR(10) NOT NULL,
                        open NUMERIC,
                        high NUMERIC,
                        low NUMERIC,
                        close NUMERIC,
                        volume BIGINT,
                        volatility NUMERIC,
                        rolling_avg NUMERIC,
                        daily_pct_change NUMERIC,
                        UNIQUE(symbol, date)
                        )
            ''')
            cursor.execute("""
                        CREATE INDEX IF NOT EXISTS idx_symbol_date
                        ON stock_data(symbol, date)
            """)
            conn.commit()


def load_prelim_data():
    from config import TICKERS

    tickers = TICKERS
    frames = []
    failed_tickers = []

    for ticker in tickers:
        try:
            data = get_prelim_data(ticker)
            if data is None or 'results' not in data:
                failed_tickers.append(ticker)
                continue
            df = pd.DataFrame(data['results'])
            if df.empty:
                continue
            df = transform_prelim_data(df, ticker)
            frames.append(df)
            time.sleep(0.5)
        except Exception as e:
            failed_tickers.append(f"{ticker}: {str(e)}")
            continue

    if not frames:
        raise ValueError("No data loaded for any ticker")

    full_df = pd.concat(frames, ignore_index=True)
    engine = sqlalchemy.create_engine(
        (f"postgresql+pg8000://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:"
         f"{DB_PORT}/{DB_NAME}")
    )
    full_df.to_sql('stock_data', engine, if_exists='append', index=False)

    return len(full_df), failed_tickers


def load_daily_data(date):
    from config import TICKERS

    frames = []
    tickers = TICKERS
    failed_tickers = []

    for ticker in tickers:
        try:
            res = get_daily_data(ticker, date)
            if res is None:
                failed_tickers.append(ticker)
            df = pd.Series(res).to_frame()
            if df.empty:
                continue
            df = transform_daily_data(df, ticker, date)
            frames.append(df)
            time.sleep(0.5)
        except Exception as e:
            failed_tickers.append(f"{ticker}: {str(e)}")
            raise ValueError(f"Error loading data for {ticker}: {str(e)}")
    if not frames:
        raise ValueError("No data loaded for any ticker")

    full_df = pd.concat(frames, ignore_index=True)
    engine = sqlalchemy.create_engine(
        (f"postgresql+pg8000://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:"
         f"{DB_PORT}/{DB_NAME}")
    )
    full_df.to_sql('stock_data', engine, if_exists='append', index=False)
    return len(full_df), failed_tickers
