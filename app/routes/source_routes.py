
import os
import uuid
import json

from app.services.knowledge_analysis_service import (
    analyze_source_text
)
from urllib.parse import urlsplit
from app.services.document_service import extract_document

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    current_app
)

from app.utils.database import get_db_connection


source = Blueprint("source", __name__)


ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def admin_required():
    return session.get("admin_id") is not None


def get_upload_folder():
    """
    Menentukan folder penyimpanan dokumen.
    Folder berada di luar static.
    """
    return os.path.abspath(
        os.path.join(
            current_app.root_path,
            "..",
            "uploads",
            "sources"
        )
    )


@source.route("/admin/sources")
def sources():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    id,
                    title,
                    source_type,
                    source_url,
                    description,
                    status,
                    created_at
                FROM information_sources
                ORDER BY created_at DESC
            """)

            sources_data = cursor.fetchall()

        return render_template(
            "admin/sources.html",
            sources=sources_data
        )

    except Exception as error:
        print(f"Source error: {error}")
        flash("Gagal mengambil data sumber informasi.", "error")
        return redirect(url_for("auth.dashboard"))

    finally:
        if connection:
            connection.close()


@source.route("/admin/sources/add", methods=["POST"])
def add_source():

    if not admin_required():
        return redirect(url_for("auth.login"))

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    source_type = request.form.get("source_type", "").strip()

    if not title:
        flash("Judul sumber informasi wajib diisi.", "error")
        return redirect(url_for("source.sources"))

    if source_type not in {"file", "url"}:
        flash("Jenis sumber informasi tidak valid.", "error")
        return redirect(url_for("source.sources"))

    file_path = None
    source_url = None
    saved_file = None

    # =====================================
    # 1. Jika sumber berupa URL
    # =====================================
    if source_type == "url":

        source_url = request.form.get("source_url", "").strip()

        if not source_url:
            flash("URL sumber informasi wajib diisi.", "error")
            return redirect(url_for("source.sources"))

        try:
            parsed_url = urlsplit(source_url)

            if (
                parsed_url.scheme not in {"http", "https"}
                or not parsed_url.hostname
                or parsed_url.username
                or parsed_url.password
            ):
                raise ValueError("URL tidak valid")

        except ValueError:
            flash("Format URL tidak valid.", "error")
            return redirect(url_for("source.sources"))

        database_source_type = "url"

    # =====================================
    # 2. Jika sumber berupa dokumen
    # =====================================
    else:

        uploaded_file = request.files.get("source_file")

        if not uploaded_file or not uploaded_file.filename:
            flash("Silakan pilih dokumen terlebih dahulu.", "error")
            return redirect(url_for("source.sources"))

        original_filename = uploaded_file.filename
        extension = os.path.splitext(original_filename)[1].lower().lstrip(".")

        if extension not in ALLOWED_EXTENSIONS:
            flash("Format file harus PDF, DOCX, atau TXT.", "error")
            return redirect(url_for("source.sources"))

        if request.content_length and request.content_length > MAX_FILE_SIZE:
            flash("Ukuran file maksimal 10 MB.", "error")
            return redirect(url_for("source.sources"))

        # Nama file dibuat acak agar tidak bentrok
        new_filename = f"{uuid.uuid4().hex}.{extension}"

        upload_folder = get_upload_folder()
        os.makedirs(upload_folder, exist_ok=True)

        saved_file = os.path.join(upload_folder, new_filename)

        try:
            uploaded_file.save(saved_file)

            if os.path.getsize(saved_file) == 0:
                os.remove(saved_file)
                flash("File yang diunggah kosong.", "error")
                return redirect(url_for("source.sources"))

            if os.path.getsize(saved_file) > MAX_FILE_SIZE:
                os.remove(saved_file)
                flash("Ukuran file maksimal 10 MB.", "error")
                return redirect(url_for("source.sources"))

        except Exception as error:
            print(f"File upload error: {error}")

            if saved_file and os.path.exists(saved_file):
                os.remove(saved_file)

            flash("Gagal menyimpan dokumen.", "error")
            return redirect(url_for("source.sources"))

        # Path relatif yang disimpan ke database
        file_path = os.path.join(
            "uploads",
            "sources",
            new_filename
        )

        database_source_type = extension

    # =====================================
    # 3. Simpan informasi ke database
    # =====================================
    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO information_sources (
                    title,
                    source_type,
                    source_url,
                    file_path,
                    description,
                    status,
                    uploaded_by
                )
                VALUES (%s, %s, %s, %s, %s, 'waiting', %s)
                """,
                (
                    title,
                    database_source_type,
                    source_url,
                    file_path,
                    description or None,
                    session.get("admin_id")
                )
            )

        connection.commit()

        flash("Sumber informasi berhasil ditambahkan.", "success")

    except Exception as error:

        if connection:
            connection.rollback()

        # Hapus file jika penyimpanan database gagal
        if saved_file and os.path.exists(saved_file):
            os.remove(saved_file)

        print(f"Add source error: {error}")
        flash("Sumber informasi gagal disimpan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("source.sources"))


@source.route(
    "/admin/sources/<int:source_id>/archive",
    methods=["POST"]
)
def archive_source(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE information_sources
                SET status = 'archived'
                WHERE id = %s AND status != 'archived'
                """,
                (source_id,)
            )

            if cursor.rowcount == 0:
                flash(
                    "Sumber tidak ditemukan atau sudah diarsipkan.",
                    "error"
                )
            else:
                flash("Sumber informasi berhasil diarsipkan.", "success")

        connection.commit()

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Archive source error: {error}")
        flash("Sumber informasi gagal diarsipkan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("source.sources"))


@source.route(
    "/admin/sources/<int:source_id>/restore",
    methods=["POST"]
)
def restore_source(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE information_sources
                SET status = 'waiting'
                WHERE id = %s AND status = 'archived'
                """,
                (source_id,)
            )

            if cursor.rowcount == 0:
                flash(
                    "Sumber tidak ditemukan atau belum diarsipkan.",
                    "error"
                )
            else:
                flash("Sumber informasi berhasil dipulihkan.", "success")

        connection.commit()

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Restore source error: {error}")
        flash("Sumber informasi gagal dipulihkan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("source.sources"))



@source.route("/admin/sources/<int:source_id>")
def source_detail(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            # 1. Mengambil informasi sumber
            cursor.execute(
                """
                SELECT
                    id,
                    title,
                    source_type,
                    source_url,
                    file_path,
                    description,
                    status,
                    created_at,
                    updated_at
                FROM information_sources
                WHERE id = %s
                LIMIT 1
                """,
                (source_id,)
            )

            source_data = cursor.fetchone()

            if not source_data:
                flash("Sumber informasi tidak ditemukan.", "error")
                return redirect(url_for("source.sources"))

            # 2. Mengambil hasil pemrosesan terbaru
            cursor.execute(
                """
            SELECT
                id,
                status,
                extracted_text,
                analysis_result,
                processing_error,
                processed_at
                FROM source_processing_results
                WHERE source_id = %s
                ORDER BY processed_at DESC, id DESC
                LIMIT 1
                """,
                (source_id,)
            )

            processing_result = cursor.fetchone()
            analysis_data = None

            if (
                processing_result
                and processing_result.get("analysis_result")
            ):
                try:
                    analysis_data = json.loads(
                        processing_result["analysis_result"]
                    )
                except (json.JSONDecodeError, TypeError):
                    analysis_data = None

        return render_template(
            "admin/source_detail.html",
            item=source_data,
            processing_result=processing_result,
            analysis_data=analysis_data
        )

    except Exception as error:
        print(f"Source detail error: {error}")
        flash("Gagal mengambil detail sumber informasi.", "error")
        return redirect(url_for("source.sources"))

    finally:
        if connection:
            connection.close()


@source.route(
    "/admin/sources/<int:source_id>/extract",
    methods=["POST"]
)
def extract_source(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        # Mengambil informasi sumber
        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT id, title, source_type, file_path, status
                FROM information_sources
                WHERE id = %s
                LIMIT 1
                """,
                (source_id,)
            )

            source_data = cursor.fetchone()

        if not source_data:
            flash("Sumber informasi tidak ditemukan.", "error")
            return redirect(url_for("source.sources"))

        if source_data["status"] == "archived":
            flash("Sumber yang diarsipkan tidak dapat diproses.", "error")
            return redirect(
                url_for("source.source_detail", source_id=source_id)
            )

        if source_data["source_type"] == "url":
            flash(
                "Ekstraksi URL belum tersedia. Saat ini hanya dokumen yang didukung.",
                "error"
            )
            return redirect(
                url_for("source.source_detail", source_id=source_id)
            )

        # Mengamankan lokasi file berdasarkan path yang tersimpan
        upload_folder = get_upload_folder()

        file_path = os.path.abspath(
            os.path.join(
                current_app.root_path,
                "..",
                source_data["file_path"]
            )
        )

        if os.path.commonpath(
            [upload_folder, file_path]
        ) != upload_folder:
            raise ValueError("Lokasi dokumen tidak valid.")

        if not os.path.isfile(file_path):
            raise FileNotFoundError("File dokumen tidak ditemukan.")

        # Mengubah status menjadi processing
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE information_sources
                SET status = 'processing'
                WHERE id = %s
                """,
                (source_id,)
            )

        connection.commit()

        # Melakukan ekstraksi dokumen
        extracted_text = extract_document(
            file_path,
            source_data["source_type"]
        )

        if not extracted_text.strip():

            processing_status = "needs_review"
            source_status = "failed"

            processing_error = (
                "Tidak ditemukan teks yang dapat diekstrak. "
                "Dokumen mungkin berupa hasil scan atau gambar. "
                "Pemeriksaan manual atau OCR diperlukan."
            )

            extracted_text = None

        else:

            processing_status = "success"
            source_status = "waiting_verification"
            processing_error = None

        # Menyimpan hasil ekstraksi
        with connection.cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO source_processing_results (
                    source_id,
                    extracted_text,
                    processing_error,
                    status
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    source_id,
                    extracted_text,
                    processing_error,
                    processing_status
                )
            )

            cursor.execute(
                """
                UPDATE information_sources
                SET status = %s
                WHERE id = %s
                """,
                (source_status, source_id)
            )

        connection.commit()

        if processing_status == "success":
            flash(
                "Dokumen berhasil diekstrak dan disimpan.",
                "success"
            )
        else:
            flash(
                "Dokumen tidak memiliki teks yang dapat dibaca. "
                "Dokumen membutuhkan pemeriksaan lebih lanjut.",
                "error"
            )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Document extraction error: {error}")

        # Mencatat kegagalan pemrosesan
        if connection:
            try:
                with connection.cursor() as cursor:

                    cursor.execute(
                        """
                        INSERT INTO source_processing_results (
                            source_id,
                            processing_error,
                            status
                        )
                        VALUES (%s, %s, 'failed')
                        """,
                        (
                            source_id,
                            str(error)[:1000]
                        )
                    )

                    cursor.execute(
                        """
                        UPDATE information_sources
                        SET status = 'failed'
                        WHERE id = %s
                        """,
                        (source_id,)
                    )

                connection.commit()

            except Exception as log_error:
                connection.rollback()
                print(f"Extraction log error: {log_error}")

        flash("Gagal memproses dokumen.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("source.source_detail", source_id=source_id)
    )


# ==========================================
# MENYETUJUI DOKUMEN
# ==========================================

@source.route(
    "/admin/sources/<int:source_id>/approve",
    methods=["POST"]
)
def approve_source(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            # Pastikan dokumen memang menunggu verifikasi
            cursor.execute(
                """
                SELECT id
                FROM information_sources
                WHERE id = %s
                  AND status = 'waiting_verification'
                LIMIT 1
                """,
                (source_id,)
            )

            source_data = cursor.fetchone()

            if not source_data:
                flash(
                    "Dokumen tidak ditemukan atau belum siap diverifikasi.",
                    "error"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            # Pastikan ekstraksi berhasil dan teks tersedia
            cursor.execute(
                """
                SELECT id
                FROM source_processing_results
                WHERE source_id = %s
                  AND status = 'success'
                  AND extracted_text IS NOT NULL
                  AND TRIM(extracted_text) != ''
                ORDER BY processed_at DESC, id DESC
                LIMIT 1
                """,
                (source_id,)
            )

            processing_data = cursor.fetchone()

            if not processing_data:
                flash(
                    "Dokumen belum memiliki hasil ekstraksi yang valid.",
                    "error"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            # Ubah status dokumen menjadi approved
            cursor.execute(
                """
                UPDATE information_sources
                SET status = 'approved'
                WHERE id = %s
                  AND status = 'waiting_verification'
                """,
                (source_id,)
            )

            if cursor.rowcount != 1:
                raise ValueError("Status dokumen gagal diperbarui.")

        connection.commit()

        flash(
            "Dokumen berhasil disetujui. Selanjutnya informasi dapat diolah menjadi Knowledge Base.",
            "success"
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Approve source error: {error}")
        flash("Gagal menyetujui dokumen.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("source.source_detail", source_id=source_id)
    )


# ==========================================
# MENOLAK DOKUMEN
# ==========================================

@source.route(
    "/admin/sources/<int:source_id>/reject",
    methods=["POST"]
)
def reject_source(source_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute(
                """
                UPDATE information_sources
                SET status = 'rejected'
                WHERE id = %s
                  AND status = 'waiting_verification'
                """,
                (source_id,)
            )

            if cursor.rowcount != 1:
                flash(
                    "Dokumen tidak ditemukan atau belum siap ditolak.",
                    "error"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

        connection.commit()

        flash(
            "Dokumen berhasil ditolak.",
            "success"
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print(f"Reject source error: {error}")
        flash("Gagal menolak dokumen.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(
        url_for("source.source_detail", source_id=source_id)
    )


@source.route(
    "/admin/sources/<int:source_id>/analyze",
    methods=["POST"]
)
def analyze_source(source_id):

    if not admin_required():
        return redirect(url_for("auth.login"))

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # 1. Memeriksa sumber informasi.
            cursor.execute(
                """
                SELECT id, title, status
                FROM information_sources
                WHERE id = %s
                LIMIT 1
                """,
                (source_id,)
            )

            source_item = cursor.fetchone()

            if not source_item:
                flash("Sumber informasi tidak ditemukan.", "danger")
                return redirect(url_for("source.source_list"))

            if source_item["status"] != "approved":
                flash(
                    "Sumber harus disetujui sebelum dianalisis.",
                    "warning"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            # 2. Mengambil hasil ekstraksi terbaru.
            cursor.execute(
                """
                SELECT id, extracted_text
                FROM source_processing_results
                WHERE source_id = %s
                  AND status = 'success'
                  AND extracted_text IS NOT NULL
                ORDER BY processed_at DESC, id DESC
                LIMIT 1
                """,
                (source_id,)
            )

            processing_result = cursor.fetchone()

            if not processing_result or not processing_result["extracted_text"]:
                flash(
                    "Teks hasil ekstraksi belum tersedia.",
                    "warning"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            result_id = processing_result["id"]
            extracted_text = processing_result["extracted_text"]

            # 3. Menganalisis dokumen menggunakan Gemini.
            analysis_result = analyze_source_text(extracted_text)

            # 4. Menyimpan hasil analisis sebagai JSON.
            cursor.execute(
                """
                UPDATE source_processing_results
                SET analysis_result = %s
                WHERE id = %s
                """,
                (
                    json.dumps(
                        analysis_result,
                        ensure_ascii=False
                    ),
                    result_id
                )
            )

            connection.commit()

            flash(
                "Analisis Gemini berhasil diselesaikan!",
                "success"
            )

    except Exception:
        connection.rollback()

        current_app.logger.exception(
            "Gagal menganalisis sumber informasi."
        )

        flash(
            "Analisis gagal. Periksa konfigurasi Gemini dan coba kembali.",
            "danger"
        )

    finally:
        connection.close()

    return redirect(
        url_for("source.source_detail", source_id=source_id)
    )


@source.route(
    "/admin/sources/<int:source_id>/create-knowledge",
    methods=["POST"]
)
def create_knowledge_from_analysis(source_id):

    if not admin_required():
        return redirect(url_for("auth.login"))

    try:
        candidate_index = int(
            request.form.get("candidate_index", -1)
        )
    except (ValueError, TypeError):
        flash("Indeks kandidat tidak valid.", "danger")
        return redirect(
            url_for("source.source_detail", source_id=source_id)
        )

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Memastikan sumber masih disetujui.
            cursor.execute(
                """
                SELECT id, status
                FROM information_sources
                WHERE id = %s
                LIMIT 1
                """,
                (source_id,)
            )

            source_item = cursor.fetchone()

            if not source_item or source_item["status"] != "approved":
                flash(
                    "Sumber informasi tidak tersedia atau belum disetujui.",
                    "warning"
                )
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            # Mengambil hasil analisis terbaru.
            cursor.execute(
                """
                SELECT analysis_result
                FROM source_processing_results
                WHERE source_id = %s
                  AND status = 'success'
                  AND analysis_result IS NOT NULL
                ORDER BY processed_at DESC, id DESC
                LIMIT 1
                """,
                (source_id,)
            )

            result = cursor.fetchone()

            if not result:
                flash("Hasil analisis tidak ditemukan.", "warning")
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            analysis_data = json.loads(result["analysis_result"])
            candidates = analysis_data.get("candidates", [])

            if (
                candidate_index < 0
                or candidate_index >= len(candidates)
            ):
                flash("Kandidat tidak ditemukan.", "danger")
                return redirect(
                    url_for("source.source_detail", source_id=source_id)
                )

            candidate = candidates[candidate_index]

            title = candidate["title"].strip()
            content = candidate["content"].strip()
            keywords = ", ".join(candidate.get("keywords", []))

            # Mencocokkan kategori berdasarkan nama.
            category_id = None
            suggested_category = candidate.get(
                "suggested_category", ""
            ).strip()

            if suggested_category:
                cursor.execute(
                    """
                    SELECT id
                    FROM categories
                    WHERE LOWER(name) = LOWER(%s)
                      AND is_active = 1
                    LIMIT 1
                    """,
                    (suggested_category,)
                )

                category = cursor.fetchone()

                if category:
                    category_id = category["id"]

            # Membuat Knowledge Base sebagai draft.
            cursor.execute(
                """
                INSERT INTO knowledge_items (
                    category_id,
                    title,
                    content,
                    keywords,
                    status
                )
                VALUES (%s, %s, %s, %s, 'draft')
                """,
                (
                    category_id,
                    title,
                    content,
                    keywords
                )
            )

            knowledge_id = cursor.lastrowid

            # Menghubungkan Knowledge Base dengan sumber.
            cursor.execute(
                """
                INSERT INTO knowledge_source_references (
                    knowledge_id,
                    source_id,
                    page_number,
                    section_name,
                    notes
                )
                VALUES (%s, %s, NULL, %s, %s)
                """,
                (
                    knowledge_id,
                    source_id,
                    candidate.get("section_name"),
                    "Kandidat dibuat dengan bantuan Gemini. "
                    "Wajib diperiksa dan diverifikasi admin."
                )
            )

            connection.commit()

            flash(
                "Kandidat berhasil disimpan sebagai Draft Knowledge Base.",
                "success"
            )

    except Exception:
        connection.rollback()

        current_app.logger.exception(
            "Gagal menyimpan kandidat Knowledge Base."
        )

        flash(
            "Gagal menyimpan kandidat. Silakan periksa kembali.",
            "danger"
        )

    finally:
        connection.close()

    return redirect(
        url_for("source.source_detail", source_id=source_id)
    )
