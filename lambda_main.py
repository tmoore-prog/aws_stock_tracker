from database import check_db_status, drop_db_table, create_table
from database import load_prelim_data, load_daily_data
from reporting import send_report_email
from datetime import datetime, timedelta


def get_last_trading_day():
    '''Helper function for getting only trading days (no weekends)'''
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    while yesterday.weekday() >= 5:
        yesterday -= timedelta(days=1)
    return yesterday


def lambda_handler(event, context):
    """
    AWS Lambda entry point
    Event types:
    -{'job_type': 'initialize'} - Set up database with historical data
    -{'job_type': 'daily_update'} - Load previous day's trading data
    -{'job_type': 'weekly_report} - Send weekly email report
    """

    job_type = event.get('job_type', 'daily_update')

    try:
        if job_type == 'initialize':
            print("Initializing database with historical data...")
            drop_db_table()
            create_table()
            load_prelim_data()
            return {'statusCode': 200, 'body': 'Database initialized '
                    'successfully!'}

        elif job_type == 'daily_update':
            target_date = get_last_trading_day()
            print(f"Loading data for {target_date}")
            load_daily_data(target_date)
            return {'statusCode': 200, 'body': 'Daily data loaded '
                    f'for {target_date}'}

        elif job_type == 'weekly_report':
            print("Sending weekly report...")
            send_report_email()
            return {'statusCode': 200, 'body': 'Weekly report sent '
                    'successfully!'}

    except Exception as e:
        print(f"Error: {str(e)}")
        return {'statusCode': 500, 'body': f'Error: {str(e)}'}
