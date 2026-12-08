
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


knowledge = Blueprint("knowledge", __name__)


def admin_required():
    return session.get("admin_id") is not None


# ==========================================
# MENAMPILKAN DAFTAR KNOWLEDGE BASE
# ==========================================

@knowledge.route("/admin/knowledge")
def knowledge_list():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    ki.id,
                    ki.title,
                    ki.keywords,
                    ki.status,
                    ki.created_at,
                    c.name AS category_name
                FROM knowledge_items ki
                LEFT JOIN categories c
                    ON ki.category_id = c.id
                ORDER BY ki.created_at DESC, ki.id DESC
            """)

            knowledge_data = cursor.fetchall()

        return render_template(
            "admin/knowledge.html",
            knowledge_items=knowledge_data
        )

    except Exception as error:
        print(f"Knowledge list error: {error}")
        flash("Gagal mengambil data Knowledge Base.", "error")
        return redirect(url_for("auth.dashboard"))

    finally:
        if connection:
            connection.close()


# ==========================================
# MENAMPILKAN FORM TAMBAH KNOWLEDGE
# ==========================================

@knowledge.route("/admin/knowledge/add", methods=["GET", "POST"])
def add_knowledge():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        # Mengambil kategori aktif
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, name
                FROM categories
                WHERE is_active = 1
                ORDER BY name ASC
            """)

            categories_data = cursor.fetchall()

            # Mengambil sumber informasi yang sudah disetujui
            cursor.execute("""
                SELECT id, title
                FROM information_sources
                WHERE status = 'approved'
                ORDER BY title ASC
            """)

            sources_data = cursor.fetchall()

        if request.method == "GET":
            return render_template(
                "admin/knowledge_add.html",
                categories=categories_data,
                sources=sources_data
            )

        # Mengambil data dari form
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        keywords = request.form.get("keywords", "").strip()

        category_id = request.form.get("category_id", "").strip()
        source_id = request.form.get("source_id", "").strip()

        page_number = request.form.get("page_number", "").strip()
        section_name = request.form.get("section_name", "").strip()
        notes = request.form.get("notes", "").strip()

        # Validasi data wajib
        if not title or not content:
            flash("Judul dan isi informasi wajib diisi.", "error")

            return render_template(
                "admin/knowledge_add.html",
                categories=categories_data,
                sources=sources_data
            )

        # Validasi kategori
        if category_id:
            cursor_category = connection.cursor()

            cursor_category.execute("""
                SELECT id
                FROM categories
                WHERE id = %s AND is_active = 1
            """, (category_id,))

            category_exists = cursor_category.fetchone()
            cursor_category.close()

            if not category_exists:
                flash("Kategori tidak valid.", "error")

                return render_template(
                    "admin/knowledge_add.html",
                    categories=categories_data,
                    sources=sources_data
                )

        # Validasi sumber
        if source_id:
            cursor_source = connection.cursor()

            cursor_source.execute("""
                SELECT id
                FROM information_sources
                WHERE id = %s AND status = 'approved'
            """, (source_id,))

            source_exists = cursor_source.fetchone()
            cursor_source.close()

            if not source_exists:
                flash("Sumber informasi tidak valid atau belum disetujui.", "error")

                return render_template(
                    "admin/knowledge_add.html",
                    categories=categories_data,
                    sources=sources_data
                )

        # Validasi nomor halaman
        if page_number:
            try:
                page_number = int(page_number)

                if page_number < 1:
                    raise ValueError

            except ValueError:
                flash("Nomor halaman harus berupa angka positif.", "error")

                return render_template(
                    "admin/knowledge_add.html",
                    categories=categories_data,
                    sources=sources_data
                )

        else:
            page_number = None

        # Menyimpan Knowledge Base
        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO knowledge_items (
                    category_id,
                    title,
                    content,
                    keywords,
                    status
                )
                VALUES (%s, %s, %s, %s, 'draft')
            """, (
                category_id or None,
                title,
                content,
                keywords or None
            ))

            knowledge_id = cursor.lastrowid

            # Menghubungkan Knowledge Base dengan sumber
            if source_id:
                cursor.execute("""
                    INSERT INTO knowledge_source_references (
                        knowledge_id,
                        source_id,
                        page_number,
                        section_name,
                        notes
                    )
                    VALUES (%s, %s, %s, %s, %s)
                """, (
                    knowledge_id,
                    source_id,
                    page_number,
                    section_name or None,
                    notes or None
                ))

        connection.commit()

        flash(
            "Informasi berhasil ditambahkan dan menunggu verifikasi.",
            "success"
        )

        return redirect(url_for("knowledge.knowledge_list"))

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Add knowledge error: {error}")
        flash("Informasi gagal ditambahkan.", "error")

        return redirect(url_for("knowledge.add_knowledge"))

    finally:
        if connection:
            connection.close()


# ==========================================
# DETAIL KNOWLEDGE BASE
# ==========================================

@knowledge.route("/admin/knowledge/<int:knowledge_id>")
def knowledge_detail(knowledge_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    ki.*,
                    c.name AS category_name
                FROM knowledge_items ki
                LEFT JOIN categories c
                    ON ki.category_id = c.id
                WHERE ki.id = %s
            """, (knowledge_id,))

            item = cursor.fetchone()

            if not item:
                flash("Informasi tidak ditemukan.", "error")
                return redirect(url_for("knowledge.knowledge_list"))

            cursor.execute("""
                SELECT
                    ksr.id,
                    ksr.page_number,
                    ksr.section_name,
                    ksr.notes,
                    s.title AS source_title
                FROM knowledge_source_references ksr
                JOIN information_sources s
                    ON ksr.source_id = s.id
                WHERE ksr.knowledge_id = %s
            """, (knowledge_id,))

            references = cursor.fetchall()

        return render_template(
            "admin/knowledge_detail.html",
            item=item,
            references=references
        )

    except Exception as error:
        print(f"Knowledge detail error: {error}")
        flash("Gagal mengambil detail informasi.", "error")
        return redirect(url_for("knowledge.knowledge_list"))

    finally:
        if connection:
            connection.close()


# ==========================================
# EDIT KNOWLEDGE BASE
# ==========================================

@knowledge.route(
    "/admin/knowledge/<int:knowledge_id>/edit",
    methods=["GET", "POST"]
)
def edit_knowledge(knowledge_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT *
                FROM knowledge_items
                WHERE id = %s
            """, (knowledge_id,))

            item = cursor.fetchone()

            if not item:
                flash("Informasi tidak ditemukan.", "error")
                return redirect(url_for("knowledge.knowledge_list"))

            if item["status"] == "archived":
                flash(
                    "Informasi yang diarsipkan harus dipulihkan terlebih dahulu.",
                    "error"
                )
                return redirect(
                    url_for("knowledge.knowledge_detail", knowledge_id=knowledge_id)
                )

            cursor.execute("""
                SELECT id, name
                FROM categories
                WHERE is_active = 1
                ORDER BY name ASC
            """)

            categories_data = cursor.fetchall()

            cursor.execute("""
                SELECT id, title
                FROM information_sources
                WHERE status = 'approved'
                ORDER BY title ASC
            """)

            sources_data = cursor.fetchall()

            cursor.execute("""
                SELECT *
                FROM knowledge_source_references
                WHERE knowledge_id = %s
                ORDER BY id DESC
                LIMIT 1
            """, (knowledge_id,))

            reference = cursor.fetchone()

        if request.method == "GET":
            return render_template(
                "admin/knowledge_edit.html",
                item=item,
                categories=categories_data,
                sources=sources_data,
                reference=reference
            )

        # Mengambil data form
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        keywords = request.form.get("keywords", "").strip()

        category_id = request.form.get("category_id", "").strip()
        source_id = request.form.get("source_id", "").strip()

        page_number = request.form.get("page_number", "").strip()
        section_name = request.form.get("section_name", "").strip()
        notes = request.form.get("notes", "").strip()

        if not title or not content:
            flash("Judul dan isi informasi wajib diisi.", "error")

            return redirect(
                url_for("knowledge.edit_knowledge", knowledge_id=knowledge_id)
            )

        # Validasi kategori
        if category_id:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id
                    FROM categories
                    WHERE id = %s AND is_active = 1
                """, (category_id,))

                if not cursor.fetchone():
                    flash("Kategori tidak valid.", "error")
                    return redirect(
                        url_for("knowledge.edit_knowledge", knowledge_id=knowledge_id)
                    )

        # Validasi sumber dokumen
        if source_id:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id
                    FROM information_sources
                    WHERE id = %s AND status = 'approved'
                """, (source_id,))

                if not cursor.fetchone():
                    flash("Sumber dokumen tidak valid.", "error")
                    return redirect(
                        url_for("knowledge.edit_knowledge", knowledge_id=knowledge_id)
                    )

        # Validasi nomor halaman
        if page_number:
            try:
                page_number = int(page_number)

                if page_number < 1:
                    raise ValueError

            except ValueError:
                flash("Nomor halaman harus berupa angka positif.", "error")
                return redirect(
                    url_for("knowledge.edit_knowledge", knowledge_id=knowledge_id)
                )
        else:
            page_number = None

        with connection.cursor() as cursor:

            # Setiap perubahan membuat informasi kembali menjadi draft
            cursor.execute("""
                UPDATE knowledge_items
                SET
                    category_id = %s,
                    title = %s,
                    content = %s,
                    keywords = %s,
                    status = 'draft',
                    verified_at = NULL
                WHERE id = %s
            """, (
                category_id or None,
                title,
                content,
                keywords or None,
                knowledge_id
            ))

            # Periksa apakah referensi sebelumnya sudah ada
            cursor.execute("""
                SELECT id
                FROM knowledge_source_references
                WHERE knowledge_id = %s
                ORDER BY id DESC
                LIMIT 1
            """, (knowledge_id,))

            existing_reference = cursor.fetchone()

            if source_id:

                if existing_reference:
                    cursor.execute("""
                        UPDATE knowledge_source_references
                        SET
                            source_id = %s,
                            page_number = %s,
                            section_name = %s,
                            notes = %s
                        WHERE id = %s
                    """, (
                        source_id,
                        page_number,
                        section_name or None,
                        notes or None,
                        existing_reference["id"]
                    ))

                else:
                    cursor.execute("""
                        INSERT INTO knowledge_source_references (
                            knowledge_id,
                            source_id,
                            page_number,
                            section_name,
                            notes
                        )
                        VALUES (%s, %s, %s, %s, %s)
                    """, (
                        knowledge_id,
                        source_id,
                        page_number,
                        section_name or None,
                        notes or None
                    ))

            elif existing_reference:
                cursor.execute("""
                    DELETE FROM knowledge_source_references
                    WHERE knowledge_id = %s
                """, (knowledge_id,))

        connection.commit()

        flash(
            "Informasi berhasil diperbarui dan kembali menjadi draft untuk diverifikasi.",
            "success"
        )

        return redirect(
            url_for("knowledge.knowledge_detail", knowledge_id=knowledge_id)
        )

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Edit knowledge error: {error}")
        flash("Informasi gagal diperbarui.", "error")

        return redirect(
            url_for("knowledge.knowledge_list")
        )

    finally:
        if connection:
            connection.close()


# ==========================================
# MENYETUJUI KNOWLEDGE BASE
# ==========================================

@knowledge.route(
    "/admin/knowledge/<int:knowledge_id>/approve",
    methods=["POST"]
)
def approve_knowledge(knowledge_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                UPDATE knowledge_items
                SET
                    status = 'approved',
                    verified_at = NOW()
                WHERE id = %s
                    AND status = 'draft'
            """, (knowledge_id,))

            if cursor.rowcount == 0:
                connection.rollback()
                flash(
                    "Informasi tidak ditemukan atau bukan berstatus draft.",
                    "error"
                )
            else:
                connection.commit()
                flash(
                    "Informasi berhasil disetujui dan siap digunakan chatbot.",
                    "success"
                )

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Approve knowledge error: {error}")
        flash("Informasi gagal disetujui.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("knowledge.knowledge_detail", knowledge_id=knowledge_id)
    )


# ==========================================
# MENGARSIPKAN KNOWLEDGE BASE
# ==========================================

@knowledge.route(
    "/admin/knowledge/<int:knowledge_id>/archive",
    methods=["POST"]
)
def archive_knowledge(knowledge_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_items
                SET status = 'archived'
                WHERE id = %s
                    AND status IN ('draft', 'approved')
            """, (knowledge_id,))

            if cursor.rowcount == 0:
                connection.rollback()
                flash(
                    "Informasi tidak ditemukan atau sudah diarsipkan.",
                    "error"
                )
            else:
                connection.commit()
                flash("Informasi berhasil diarsipkan.", "success")

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Archive knowledge error: {error}")
        flash("Informasi gagal diarsipkan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("knowledge.knowledge_detail", knowledge_id=knowledge_id)
    )


# ==========================================
# MEMULIHKAN KNOWLEDGE BASE
# ==========================================

@knowledge.route(
    "/admin/knowledge/<int:knowledge_id>/restore",
    methods=["POST"]
)
def restore_knowledge(knowledge_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE knowledge_items
                SET
                    status = 'draft',
                    verified_at = NULL
                WHERE id = %s
                    AND status = 'archived'
            """, (knowledge_id,))

            if cursor.rowcount == 0:
                connection.rollback()
                flash(
                    "Informasi tidak ditemukan atau bukan arsip.",
                    "error"
                )
            else:
                connection.commit()
                flash(
                    "Informasi berhasil dipulihkan sebagai draft.",
                    "success"
                )

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Restore knowledge error: {error}")
        flash("Informasi gagal dipulihkan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("knowledge.knowledge_detail", knowledge_id=knowledge_id)
    )
