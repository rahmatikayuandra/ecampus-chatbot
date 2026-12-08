
import logging

from flask import (
    Blueprint,
    request,
    jsonify,
    session,
    render_template
)

from app.services.chat_service import (
    get_or_create_conversation,
    process_chat_message
)

from app.utils.database import get_db_connection


chat = Blueprint("chat", __name__)


@chat.route("/api/chat/message", methods=["POST"])
def send_message():
    """
    Menerima pertanyaan pengguna dan
    mengembalikan jawaban chatbot dalam JSON.
    """

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Format permintaan tidak valid."
        }), 400

    question = data.get("message")

    if not isinstance(question, str) or not question.strip():
        return jsonify({
            "success": False,
            "message": "Pertanyaan tidak boleh kosong."
        }), 400

    try:
        # Mengambil atau membuat percakapan anonim.
        conversation_id, session_token = (
            get_or_create_conversation(
                session.get("chat_session_token")
            )
        )

        # Menyimpan identitas sesi dalam Flask session.
        session["chat_session_token"] = session_token
        session["chat_conversation_id"] = conversation_id
        session.permanent = True

        # Memproses pertanyaan melalui Chat Service.
        result = process_chat_message(
            conversation_id,
            question
        )

        return jsonify({
            "success": True,
            "conversation_id": conversation_id,
            "user_message_id": result["user_message_id"],
            "bot_message_id": result["bot_message_id"],
            "question": question.strip(),
            "answer": result["answer"],
            "answer_mode": result["answer_mode"],
            "used_knowledge": result["used_knowledge"],
            "sources": result["sources"],
            "campus_links": result.get("campus_links", [])
        }), 200

    except ValueError as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:
        logging.exception("Terjadi kesalahan pada endpoint chatbot.")

        return jsonify({
            "success": False,
            "message": (
                "Maaf, terjadi gangguan pada chatbot. "
                "Silakan coba kembali."
            )
        }), 500


@chat.route("/api/chat/history", methods=["GET"])
def chat_history():
    """
    Mengambil riwayat pesan dari sesi anonim
    yang sedang digunakan.
    """

    session_token = session.get("chat_session_token")

    if not session_token:
        return jsonify({
            "success": True,
            "messages": []
        }), 200

    try:
        conversation_id, session_token = (
            get_or_create_conversation(session_token)
        )

        session["chat_session_token"] = session_token
        session["chat_conversation_id"] = conversation_id
        session.permanent = True

        connection = get_db_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        id,
                        sender,
                        message_text,
                        created_at
                    FROM messages
                    WHERE conversation_id = %s
                    ORDER BY id ASC
                """, (conversation_id,))

                rows = cursor.fetchall()

                messages = []

                for row in rows:
                    messages.append({
                        "id": row["id"],
                        "sender": row["sender"],
                        "message": row["message_text"],
                        "created_at": (
                            row["created_at"].isoformat()
                            if row["created_at"]
                            else None
                        )
                    })

            return jsonify({
                "success": True,
                "conversation_id": conversation_id,
                "messages": messages
            }), 200

        finally:
            connection.close()

    except Exception:
        logging.exception("Gagal mengambil riwayat percakapan.")

        return jsonify({
            "success": False,
            "message": "Riwayat percakapan gagal dimuat."
        }), 500

@chat.route("/chat")
def chat_page():
    return render_template("chat.html")


@chat.route("/api/chat/feedback", methods=["POST"])
def submit_feedback():
    """
    Menyimpan atau memperbarui feedback untuk jawaban chatbot.
    Pengguna hanya boleh memberi feedback pada pesan bot
    dari percakapan anonim miliknya sendiri.
    """

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Format permintaan tidak valid."
        }), 400

    message_id = data.get("message_id")
    rating = data.get("rating")
    comment = data.get("comment", "")

    if not isinstance(message_id, int) or isinstance(message_id, bool):
        return jsonify({
            "success": False,
            "message": "ID pesan tidak valid."
        }), 400

    if rating not in ("helpful", "not_helpful"):
        return jsonify({
            "success": False,
            "message": "Pilihan feedback tidak valid."
        }), 400

    if not isinstance(comment, str):
        return jsonify({
            "success": False,
            "message": "Komentar harus berupa teks."
        }), 400

    comment = comment.strip()

    if len(comment) > 1000:
        return jsonify({
            "success": False,
            "message": "Komentar maksimal 1000 karakter."
        }), 400

    session_token = session.get("chat_session_token")

    if not session_token:
        return jsonify({
            "success": False,
            "message": "Sesi percakapan tidak ditemukan."
        }), 401

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Pastikan pesan adalah jawaban bot
            # dari percakapan milik sesi pengguna.
            cursor.execute("""
                SELECT m.id
                FROM messages m
                INNER JOIN conversations c
                    ON c.id = m.conversation_id
                WHERE m.id = %s
                  AND m.sender = 'bot'
                  AND c.session_token = %s
                  AND c.expires_at > NOW()
                LIMIT 1
            """, (message_id, session_token))

            bot_message = cursor.fetchone()

            if not bot_message:
                return jsonify({
                    "success": False,
                    "message": "Pesan tidak ditemukan atau sesi tidak valid."
                }), 404

            # Jika feedback sudah ada, perbarui.
            cursor.execute("""
                SELECT id
                FROM feedback
                WHERE message_id = %s
                LIMIT 1
                FOR UPDATE
            """, (message_id,))

            existing_feedback = cursor.fetchone()

            if existing_feedback:
                cursor.execute("""
                    UPDATE feedback
                    SET rating = %s,
                        comment = %s
                    WHERE id = %s
                """, (
                    rating,
                    comment or None,
                    existing_feedback["id"]
                ))

            else:
                cursor.execute("""
                    INSERT INTO feedback (
                        message_id,
                        rating,
                        comment,
                        created_at
                    )
                    VALUES (%s, %s, %s, NOW())
                """, (
                    message_id,
                    rating,
                    comment or None
                ))

            connection.commit()

        return jsonify({
            "success": True,
            "message": "Terima kasih atas feedback kamu."
        }), 200

    except Exception:
        connection.rollback()
        logging.exception("Gagal menyimpan feedback.")

        return jsonify({
            "success": False,
            "message": "Feedback gagal disimpan."
        }), 500

    finally:
        connection.close()

@chat.route("/api/chat/clear", methods=["POST"])
def clear_chat():
    """
    Menghapus seluruh riwayat percakapan anonim
    milik pengguna yang sedang aktif.
    """

    session_token = session.get("chat_session_token")

    if not session_token:
        return jsonify({
            "success": False,
            "message": "Sesi percakapan tidak ditemukan."
        }), 404

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:

            # Pastikan percakapan milik sesi pengguna.
            cursor.execute("""
                SELECT id
                FROM conversations
                WHERE session_token = %s
                  AND expires_at > NOW()
                LIMIT 1
                FOR UPDATE
            """, (session_token,))

            conversation = cursor.fetchone()

            if not conversation:
                return jsonify({
                    "success": False,
                    "message": "Percakapan tidak ditemukan."
                }), 404

            conversation_id = conversation["id"]

            # Hapus feedback yang terkait dengan pesan.
            cursor.execute("""
                DELETE f
                FROM feedback f
                INNER JOIN messages m
                    ON f.message_id = m.id
                WHERE m.conversation_id = %s
            """, (conversation_id,))

            # Hapus catatan pertanyaan belum terjawab.
            cursor.execute("""
                DELETE FROM unanswered_questions
                WHERE conversation_id = %s
            """, (conversation_id,))

            # Hapus seluruh pesan percakapan.
            cursor.execute("""
                DELETE FROM messages
                WHERE conversation_id = %s
            """, (conversation_id,))

            # Hapus percakapan.
            cursor.execute("""
                DELETE FROM conversations
                WHERE id = %s
                  AND session_token = %s
            """, (conversation_id, session_token))

            connection.commit()

        # Hapus identitas percakapan dari session.
        session.pop("chat_session_token", None)
        session.pop("chat_conversation_id", None)

        return jsonify({
            "success": True,
            "message": "Percakapan berhasil dihapus."
        }), 200

    except Exception:
        connection.rollback()

        logging.exception(
            "Gagal menghapus percakapan."
        )

        return jsonify({
            "success": False,
            "message": "Percakapan gagal dihapus."
        }), 500

    finally:
        connection.close()