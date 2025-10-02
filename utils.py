import pg8000
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD


def get_db_connection():
    """Create and return a PostgreSQL database connection"""
    return pg8000.connect(
        host=DB_HOST,
        port=int(DB_PORT),
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )


def _execute_query(query, params):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()


def get_previous_closes(ticker, date, limit=4):
    """Gets last N closing prices before given date."""

    query = """SELECT close
               FROM stock_data
               WHERE symbol = %s AND date < %s
               ORDER BY date DESC
               LIMIT %s"""
    results = _execute_query(query, (ticker, date, limit))
    return [float(row[0]) for row in results] if results else []


def get_prev_close(ticker, date):
    closes = get_previous_closes(ticker, date, limit=1)
    return closes[0] if closes else None
