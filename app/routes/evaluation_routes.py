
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


evaluation = Blueprint("evaluation", __name__)


def admin_required():
    return session.get("admin_id") is not None


# ==========================================
# DASHBOARD EVALUASI CHATBOT
# ==========================================

@evaluation.route("/admin/evaluation")
def evaluation_dashboard():

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            # Menghitung total pertanyaan pengguna
            cursor.execute("""
                SELECT COUNT(*) AS total_questions
                FROM messages
                WHERE sender = 'user'
            """)
            total_questions = cursor.fetchone()["total_questions"]

            # Menghitung feedback membantu
            cursor.execute("""
                SELECT COUNT(*) AS helpful_count
                FROM feedback
                WHERE rating = 'helpful'
            """)
            helpful_count = cursor.fetchone()["helpful_count"]

            # Menghitung feedback tidak membantu
            cursor.execute("""
                SELECT COUNT(*) AS not_helpful_count
                FROM feedback
                WHERE rating = 'not_helpful'
            """)
            not_helpful_count = cursor.fetchone()["not_helpful_count"]

            # Menghitung pertanyaan yang belum terjawab
            cursor.execute("""
                SELECT COUNT(*) AS unanswered_count
                FROM unanswered_questions
                WHERE status IN ('new', 'reviewed')
            """)
            unanswered_count = cursor.fetchone()["unanswered_count"]

            # Mengambil daftar pertanyaan belum terjawab
            cursor.execute("""
                SELECT
                    id,
                    question,
                    occurrence_count,
                    status,
                    admin_notes,
                    created_at,
                    updated_at
                FROM unanswered_questions
                ORDER BY created_at DESC, id DESC
            """)
            unanswered_questions = cursor.fetchall()

            # Mengambil feedback terbaru
            cursor.execute("""
                SELECT
                    f.id,
                    f.message_id,
                    f.rating,
                    f.comment,
                    f.created_at,
                    m.message_text
                FROM feedback f
                INNER JOIN messages m
                    ON f.message_id = m.id
                ORDER BY f.created_at DESC, f.id DESC
            """)
            feedback_data = cursor.fetchall()

        return render_template(
            "admin/evaluation.html",
            total_questions=total_questions,
            helpful_count=helpful_count,
            not_helpful_count=not_helpful_count,
            unanswered_count=unanswered_count,
            unanswered_questions=unanswered_questions,
            feedback_data=feedback_data
        )

    except Exception as error:
        print(f"Evaluation dashboard error: {error}")
        flash("Gagal mengambil data evaluasi chatbot.", "error")
        return redirect(url_for("auth.dashboard"))

    finally:
        if connection:
            connection.close()


# ==========================================
# MEMPERBARUI STATUS PERTANYAAN
# ==========================================

@evaluation.route(
    "/admin/evaluation/<int:question_id>/update",
    methods=["POST"]
)
def update_unanswered_question(question_id):

    if not admin_required():
        flash("Silakan login terlebih dahulu.", "error")
        return redirect(url_for("auth.login"))

    status = request.form.get("status", "").strip()
    admin_notes = request.form.get("admin_notes", "").strip()

    allowed_statuses = ["new", "reviewed", "resolved"]

    if status not in allowed_statuses:
        flash("Status pertanyaan tidak valid.", "error")
        return redirect(url_for("evaluation.evaluation_dashboard"))

    if len(admin_notes) > 5000:
        flash("Catatan admin maksimal 5000 karakter.", "error")
        return redirect(url_for("evaluation.evaluation_dashboard"))

    connection = None

    try:
        connection = get_db_connection()

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT id
                FROM unanswered_questions
                WHERE id = %s
            """, (question_id,))

            question = cursor.fetchone()

            if not question:
                flash("Pertanyaan tidak ditemukan.", "error")
                return redirect(
                    url_for("evaluation.evaluation_dashboard")
                )

            cursor.execute("""
                UPDATE unanswered_questions
                SET
                    status = %s,
                    admin_notes = %s
                WHERE id = %s
            """, (
                status,
                admin_notes or None,
                question_id
            ))

        connection.commit()

        flash("Evaluasi pertanyaan berhasil diperbarui.", "success")

    except Exception as error:
        if connection:
            connection.rollback()

        print(f"Update unanswered question error: {error}")
        flash("Gagal memperbarui evaluasi pertanyaan.", "error")

    finally:
        if connection:
            connection.close()

    return redirect(url_for("evaluation.evaluation_dashboard"))
