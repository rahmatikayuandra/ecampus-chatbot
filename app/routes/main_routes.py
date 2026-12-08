from flask import Blueprint, jsonify

# Membuat Blueprint untuk halaman utama
main = Blueprint("main", __name__)


@main.route("/")
def home():
    return jsonify({
        "status": "success",
        "message": "Chatbot Informasi eCampus berhasil dijalankan!",
        "application": "Chatbot eCampus"
    })


@main.route("/health")
def health():
    return jsonify({
        "status": "healthy",
        "message": "Backend berjalan dengan baik."
    })