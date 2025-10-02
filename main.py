# An example ETL data pipeline for tracking stock market prices
from database import check_db_status, drop_db_table, create_table
from database import load_prelim_data, load_daily_data
import schedule
import time
from datetime import datetime, timedelta
import sys
from reporting import send_report_email


def get_last_trading_day():
    '''Helper function for getting only trading days
       (no weekends)'''
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    while yesterday.weekday() >= 5:
        yesterday -= timedelta(days=1)
    return yesterday


def morning_job():
    '''Wrapper for getting yesterdays date when job runs'''
    target_date = get_last_trading_day()
    print(f"Loading data for {target_date}")
    load_daily_data(target_date)


if __name__ == "__main__":
    print("Starting stock market tracker...")

    db_status = check_db_status()
    if db_status in ["no_database", "corrupted_database", "stale_data",
                     "empty_database", "no_table"]:
        print("Initializing database with historical data...")
        drop_db_table()
        create_table()
        load_prelim_data()
        print("Data initialization complete!")

    try:
        print("Database is current, setting up daily updates...")

        days = ['tuesday', 'wednesday', 'thursday', 'friday', 'saturday']

        for day in days:
            getattr(schedule.every(), day).at('07:00').do(morning_job)

        print("Scheduled daily updates for weekdays at 7:00 AM")

        schedule.every().saturday.at('10:00').do(send_report_email)

        print("Scheduled weekly report email for Saturday at 10:00 AM")
        print("Press Ctrl+C to stop the scheduler...")

        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        print("\nScheduler stopped. Rerun 'python main.py' to restart"
              " scheduler.")
        sys.exit()
