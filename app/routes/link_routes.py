
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from app.utils.database import get_db_connection


link = Blueprint("link", __name__)


# ==========================================
# AUTHENTICATION
# ==========================================

def admin_required():
    return session.get("admin_id") is not None


# ==========================================
# VALIDASI URL
# ==========================================

def is_valid_url(value):

    try:
        parsed_url = urlsplit(value)

        return (
            parsed_url.scheme in {"http", "https"}
            and bool(parsed_url.hostname)
            and parsed_url.username is None
            and parsed_url.password is None
            and parsed_url.port != 0
        )

    except ValueError:
        return False


# ==========================================
# HELPER: MENGAMBIL KATEGORI
# ==========================================

def get_categories(cursor):

    cursor.execute("""
        SELECT id, name
        FROM categories
        WHERE is_active = 1
        ORDER BY name ASC
    """)

    return cursor.fetchall()


# ==========================================
# DAFTAR TAUTAN KAMPUS
# ==========================================

@link.route("/admin/links")
def links():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    cl.id,
                    cl.title,
                    cl.url,
                    cl.description,
                    c.name AS category_name,
                    COUNT(DISTINCT kcl.knowledge_id)
                        AS knowledge_count

                FROM campus_links cl

                LEFT JOIN categories c
                    ON cl.category_id = c.id

                LEFT JOIN knowledge_campus_links kcl
                    ON cl.id = kcl.link_id

                GROUP BY
                    cl.id,
                    cl.title,
                    cl.url,
                    cl.description,
                    c.name

                ORDER BY cl.created_at DESC
            """)

            links_data = cursor.fetchall()

        return render_template(
            "admin/links.html",
            links=links_data
        )

    except Exception as error:

        print(f"Link list error: {error}")

        flash(
            "Gagal mengambil data tautan kampus.",
            "error"
        )

        return redirect(url_for("auth.dashboard"))

    finally:
        if connection:
            connection.close()


# ==========================================
# TAMBAH TAUTAN
# ==========================================

@link.route("/admin/links/add", methods=["GET", "POST"])
def add_link():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            if request.method == "POST":

                title = request.form.get(
                    "title", ""
                ).strip()

                url = request.form.get(
                    "url", ""
                ).strip()

                description = request.form.get(
                    "description", ""
                ).strip()

                category_id = request.form.get(
                    "category_id"
                ) or None

                if not title or not url:

                    flash(
                        "Judul dan URL wajib diisi.",
                        "error"
                    )

                elif not is_valid_url(url):

                    flash(
                        "URL harus menggunakan HTTP atau HTTPS.",
                        "error"
                    )

                else:

                    cursor.execute("""
                        INSERT INTO campus_links (
                            category_id,
                            title,
                            url,
                            description
                        )
                        VALUES (%s, %s, %s, %s)
                    """, (
                        category_id,
                        title,
                        url,
                        description or None
                    ))

                    connection.commit()

                    flash(
                        "Tautan berhasil ditambahkan.",
                        "success"
                    )

                    return redirect(
                        url_for("link.links")
                    )

            categories = get_categories(cursor)

        return render_template(
            "admin/link_add.html",
            categories=categories
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Add link error: {error}")

        flash(
            "Gagal menambahkan tautan kampus.",
            "error"
        )

        return redirect(
            url_for("link.add_link")
        )

    finally:
        if connection:
            connection.close()


# ==========================================
# EDIT TAUTAN
# ==========================================

@link.route(
    "/admin/links/edit/<int:link_id>",
    methods=["GET", "POST"]
)
def edit_link(link_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT *
                FROM campus_links
                WHERE id = %s
                LIMIT 1
            """, (link_id,))

            campus_link = cursor.fetchone()

            if not campus_link:

                flash(
                    "Tautan tidak ditemukan.",
                    "error"
                )

                return redirect(
                    url_for("link.links")
                )

            if request.method == "POST":

                title = request.form.get(
                    "title", ""
                ).strip()

                url = request.form.get(
                    "url", ""
                ).strip()

                description = request.form.get(
                    "description", ""
                ).strip()

                category_id = request.form.get(
                    "category_id"
                ) or None

                if not title or not url:

                    flash(
                        "Judul dan URL wajib diisi.",
                        "error"
                    )

                elif not is_valid_url(url):

                    flash(
                        "URL harus menggunakan HTTP atau HTTPS.",
                        "error"
                    )

                else:

                    cursor.execute("""
                        UPDATE campus_links
                        SET
                            category_id = %s,
                            title = %s,
                            url = %s,
                            description = %s
                        WHERE id = %s
                    """, (
                        category_id,
                        title,
                        url,
                        description or None,
                        link_id
                    ))

                    connection.commit()

                    flash(
                        "Tautan berhasil diperbarui.",
                        "success"
                    )

                    return redirect(
                        url_for("link.links")
                    )

            categories = get_categories(cursor)

        return render_template(
            "admin/link_edit.html",
            campus_link=campus_link,
            categories=categories
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Edit link error: {error}")

        flash(
            "Gagal memperbarui tautan.",
            "error"
        )

        return redirect(
            url_for("link.links")
        )

    finally:
        if connection:
            connection.close()


# ==========================================
# HAPUS TAUTAN
# ==========================================

@link.route(
    "/admin/links/delete/<int:link_id>",
    methods=["POST"]
)
def delete_link(link_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT id
                FROM campus_links
                WHERE id = %s
                LIMIT 1
            """, (link_id,))

            existing_link = cursor.fetchone()

            if not existing_link:

                flash(
                    "Tautan tidak ditemukan.",
                    "error"
                )

                return redirect(
                    url_for("link.links")
                )

            # Hapus hubungan dengan Knowledge Base
            cursor.execute("""
                DELETE FROM knowledge_campus_links
                WHERE link_id = %s
            """, (link_id,))

            # Hapus data tautan
            cursor.execute("""
                DELETE FROM campus_links
                WHERE id = %s
            """, (link_id,))

        connection.commit()

        flash(
            "Tautan berhasil dihapus.",
            "success"
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Delete link error: {error}")

        flash(
            "Gagal menghapus tautan.",
            "error"
        )

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("link.links")
    )
