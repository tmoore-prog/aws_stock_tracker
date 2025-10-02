from dotenv import load_dotenv
import os


load_dotenv()

POLYGON_API_KEY = os.getenv('POLYGON_API_KEY')
TICKERS = os.getenv('TICKERS').split(',')
EMAIL_USER = os.getenv('EMAIL_USER')
EMAIL_PASS = os.getenv('EMAIL_PASS')
API_BASE_URL = os.getenv('API_BASE_URL')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
