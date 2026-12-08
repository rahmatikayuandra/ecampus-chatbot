
from getpass import getpass

from werkzeug.security import generate_password_hash
from app.utils.database import get_db_connection


def create_admin():
    print("\n===================================")
    print("   PEMBUATAN AKUN ADMIN ECAMPUS")
    print("===================================\n")

    connection = None

    try:
        # Periksa apakah akun admin sudah ada
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM admins")
            result = cursor.fetchone()

            if result["total"] >= 1:
                print("Akun admin sudah tersedia.")
                print("Sistem hanya mengizinkan satu akun admin.")
                return

        # Meminta data admin
        username = input("Masukkan username: ").strip()
        email = input("Masukkan email: ").strip()

        if not username or not email:
            print("Username dan email wajib diisi.")
            return

        if "@" not in email:
            print("Format email tidak valid.")
            return

        password = getpass("Masukkan password: ")
        confirm_password = getpass("Konfirmasi password: ")

        # Validasi password
        if len(password) < 12:
            print("Password minimal harus 12 karakter.")
            return

        if password != confirm_password:
            print("Konfirmasi password tidak cocok.")
            return

        # Hash password sebelum disimpan
        password_hash = generate_password_hash(password)

        # Simpan akun admin ke database
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO admins (
                    username,
                    email,
                    password_hash
                )
                VALUES (%s, %s, %s)
                """,
                (username, email, password_hash)
            )

        connection.commit()

        print("\nAkun admin berhasil dibuat!")
        print(f"Username: {username}")
        print(f"Email: {email}")
        print("Password disimpan dalam bentuk hash.")

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"\nTerjadi kesalahan: {error}")

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    create_admin()
