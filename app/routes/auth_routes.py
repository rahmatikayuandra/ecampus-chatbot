
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from werkzeug.security import check_password_hash
from app.utils.database import get_db_connection


auth = Blueprint("auth", __name__)


@auth.route("/admin/login", methods=["GET", "POST"])
def login():

    # Jika admin sudah login, langsung ke dashboard
    if session.get("admin_id"):
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":

        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Username/email dan password wajib diisi.", "error")
            return render_template("login.html")

        connection = None

        try:
            connection = get_db_connection()

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, username, email, password_hash
                    FROM admins
                    WHERE username = %s OR email = %s
                    LIMIT 1
                    """,
                    (identifier, identifier)
                )

                admin = cursor.fetchone()

            if admin and check_password_hash(
                admin["password_hash"], password
            ):

                # Menghapus session lama
                session.clear()

                # Menyimpan identitas admin dalam session
                session["admin_id"] = admin["id"]
                session["admin_username"] = admin["username"]

                session.permanent = True

                flash("Login berhasil. Selamat datang!", "success")

                return redirect(url_for("auth.dashboard"))

            flash("Username/email atau password salah.", "error")

        except Exception as error:
            print(f"Login error: {error}")
            flash("Terjadi kesalahan saat memproses login.", "error")

        finally:
            if connection:
                connection.close()

    return render_template("login.html")



@auth.route("/admin/dashboard")
def dashboard():

    # Memeriksa apakah admin sudah login
    if not session.get("admin_id"):
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    # Nilai awal statistik
    stats = {
        "knowledge": 0,
        "sources": 0,
        "conversations": 0,
        "unanswered": 0
    }

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            # Total Knowledge Base yang sudah disetujui
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM knowledge_items
                WHERE status = 'approved'
            """)
            stats["knowledge"] = cursor.fetchone()["total"]

            # Total sumber informasi
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM information_sources
            """)
            stats["sources"] = cursor.fetchone()["total"]

            # Total percakapan
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM conversations
            """)
            stats["conversations"] = cursor.fetchone()["total"]

            # Pertanyaan yang belum terjawab
            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM unanswered_questions
                WHERE status = 'new'
            """)
            stats["unanswered"] = cursor.fetchone()["total"]

    except Exception as error:
        print(f"Dashboard database error: {error}")
        flash("Sebagian data dashboard gagal dimuat.", "error")

    finally:
        if connection:
            connection.close()

    return render_template(
        "admin/dashboard.html",
        stats=stats
    )



@auth.route("/admin/logout", methods=["POST"])
def logout():

    # Menghapus seluruh session admin
    session.clear()

    flash("Kamu berhasil logout.", "success")

    return redirect(url_for("auth.login"))
