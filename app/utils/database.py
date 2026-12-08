
import pymysql
from config import Config


def get_db_connection():
    """
    Membuat koneksi ke database MySQL.
    """

    try:
        connection = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor
        )

        return connection

    except pymysql.MySQLError as error:
        print(f"Database connection error: {error}")
        raise
