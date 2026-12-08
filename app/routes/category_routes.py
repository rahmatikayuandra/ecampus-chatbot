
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


category = Blueprint("category", __name__)


def admin_required():
    return session.get("admin_id") is not None


@category.route("/admin/categories")
def categories():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, name, description, is_active,
                       created_at, updated_at
                FROM categories
                ORDER BY is_active DESC, name ASC
            """)

            categories_data = cursor.fetchall()

        return render_template(
            "admin/categories.html",
            categories=categories_data
        )

    except Exception as error:
        print(f"Category error: {error}")
        flash("Gagal mengambil data kategori.", "error")
        return redirect(url_for("auth.dashboard"))

    finally:
        if connection:
            connection.close()


@category.route("/admin/categories/add", methods=["POST"])
def add_category():

    if not admin_required():
        return redirect(url_for("auth.login"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Nama kategori wajib diisi.", "error")
        return redirect(url_for("category.categories"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO categories (name, description)
                VALUES (%s, %s)
                """,
                (name, description or None)
            )

        connection.commit()

        flash("Kategori berhasil ditambahkan.", "success")

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Add category error: {error}")
        flash("Kategori gagal ditambahkan. Periksa apakah nama sudah digunakan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("category.categories"))


@category.route(
    "/admin/categories/<int:category_id>/edit",
    methods=["POST"]
)
def edit_category(category_id):

    if not admin_required():
        return redirect(url_for("auth.login"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Nama kategori wajib diisi.", "error")
        return redirect(url_for("category.categories"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE categories
                SET name = %s,
                    description = %s
                WHERE id = %s
                """,
                (name, description or None, category_id)
            )

            if cursor.rowcount == 0:
                flash("Kategori tidak ditemukan atau tidak berubah.", "error")
            else:
                flash("Kategori berhasil diperbarui.", "success")

        connection.commit()

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Edit category error: {error}")
        flash("Kategori gagal diperbarui. Periksa nama kategori.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("category.categories"))


@category.route(
    "/admin/categories/<int:category_id>/archive",
    methods=["POST"]
)
def archive_category(category_id):

    if not admin_required():
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE categories
                SET is_active = 0
                WHERE id = %s AND is_active = 1
                """,
                (category_id,)
            )

            if cursor.rowcount == 0:
                flash("Kategori tidak ditemukan atau sudah diarsipkan.", "error")
            else:
                flash("Kategori berhasil diarsipkan.", "success")

        connection.commit()

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Archive category error: {error}")
        flash("Kategori gagal diarsipkan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("category.categories"))


@category.route(
    "/admin/categories/<int:category_id>/restore",
    methods=["POST"]
)
def restore_category(category_id):

    if not admin_required():
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE categories
                SET is_active = 1
                WHERE id = %s AND is_active = 0
                """,
                (category_id,)
            )

        connection.commit()
        flash("Kategori berhasil diaktifkan kembali.", "success")

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Restore category error: {error}")
        flash("Kategori gagal diaktifkan kembali.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("category.categories"))
