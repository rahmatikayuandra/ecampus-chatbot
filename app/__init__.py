
from flask import Flask
from flask_wtf.csrf import CSRFProtect

from config import Config

csrf = CSRFProtect()


def create_app():

    # Menentukan lokasi folder template dan static
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static"
    )

    # Memuat konfigurasi aplikasi
    app.config.from_object(Config)

    # Memastikan secret key tersedia
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "FLASK_SECRET_KEY belum diatur di file .env"
        )

    # Mengaktifkan perlindungan CSRF
    csrf.init_app(app)

    # Mendaftarkan route utama
    from app.routes.main_routes import main
    app.register_blueprint(main)

    # Mendaftarkan route autentikasi
    from app.routes.auth_routes import auth
    app.register_blueprint(auth)

    from app.routes.category_routes import category 
    app.register_blueprint(category)

    from app.routes.source_routes import source
    app.register_blueprint(source)

    from app.routes.knowledge_routes import knowledge
    app.register_blueprint(knowledge)

    from app.routes.chat_routes import chat
    app.register_blueprint(chat)

    from app.routes.evaluation_routes import evaluation
    app.register_blueprint(evaluation)

    from app.routes.link_routes import link
    app.register_blueprint(link)

    return app
