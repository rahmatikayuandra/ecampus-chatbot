
from app.utils.database import get_db_connection


def test_connection():
    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    DATABASE() AS database_name,
                    VERSION() AS mysql_version
            """)

            result = cursor.fetchone()

            print("Koneksi database berhasil!")
            print(f"Database: {result['database_name']}")
            print(f"MySQL Version: {result['mysql_version']}")

    except Exception as error:
        print(f"Koneksi database gagal: {error}")

    finally:
        if connection:
            connection.close()
            print("Koneksi database ditutup.")


if __name__ == "__main__":
    test_connection()
