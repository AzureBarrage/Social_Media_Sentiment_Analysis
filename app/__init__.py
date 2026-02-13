from __future__ import annotations

from dotenv import load_dotenv
from flask import Flask

from .api_routes import api_bp
from .auth_routes import auth_bp
from .config import Config
from .extensions import cache, cors, db, limiter, login_manager, migrate


def create_app(config_override: dict | None = None) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(Config)

    if config_override:
        app.config.update(config_override)

    db.init_app(app)
    migrate.init_app(app, db)
    cache.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", "*")}},
        supports_credentials=True,
    )
    login_manager.init_app(app)
    limiter.init_app(app)

    @login_manager.unauthorized_handler
    def unauthorized() -> tuple[dict, int]:
        return {"error": "Authentication required"}, 401

    from .models import User  # noqa: F401

    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.get("/")
    def root() -> dict:
        return {
            "service": "Twitter Sentiment Analysis API",
            "status": "ok",
            "note": "Data source is local demo data / stored items unless an external API is explicitly configured.",
        }

    return app

