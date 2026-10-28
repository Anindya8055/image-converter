"""Application factory."""
from __future__ import annotations

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, jsonify, render_template
from flask_cors import CORS
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from config import get_config
from routes import register_blueprints
from utils.exceptions import AppError
from utils.logger import configure_logging, get_logger

csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address)
_scheduler: BackgroundScheduler | None = None


def create_app() -> Flask:
    config = get_config()
    config.ensure_storage_dirs()
    configure_logging(config.LOG_FOLDER)
    logger = get_logger(__name__)

    app = Flask(__name__)
    app.config.from_object(config)

    if config.TRUST_PROXY:
        # Behind nginx/Apache: trust one hop of X-Forwarded-* so url_for(),
        # request.scheme, and sub-path mounting (X-Forwarded-Prefix) work correctly.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    csrf.init_app(app)
    limiter.init_app(app)
    if config.CORS_ALLOWED_ORIGINS:
        CORS(app, resources={r"/api/*": {"origins": config.CORS_ALLOWED_ORIGINS}})

    register_blueprints(app)
    _apply_rate_limits(app, config)
    _register_error_handlers(app)
    _register_security_headers(app)
    _start_scheduler(config)

    @app.get("/")
    def index():
        return render_template("index.html")

    logger.info("Application initialized in %s mode", "debug" if app.debug else "production")
    return app


def _start_scheduler(config) -> None:
    """Start the background cleanup scheduler exactly once per process."""
    global _scheduler
    if _scheduler is not None:
        return

    from utils.cleanup import run_cleanup

    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(run_cleanup, "interval", minutes=config.CLEANUP_INTERVAL_MINUTES)
    _scheduler.start()


def _apply_rate_limits(app: Flask, config) -> None:
    upload_view = app.view_functions.get("upload.upload_files")
    convert_view = app.view_functions.get("convert.convert_files")
    if upload_view:
        limiter.limit(config.RATE_LIMIT_UPLOAD)(upload_view)
    if convert_view:
        limiter.limit(config.RATE_LIMIT_UPLOAD)(convert_view)


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self' "
            "https://fastclippingpath.com https://www.fastclippingpath.com",
        )
        return response


def _register_error_handlers(app: Flask) -> None:
    logger = get_logger("errors")

    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        return jsonify(exc.to_dict()), exc.status_code

    @app.errorhandler(413)
    def handle_too_large(_exc):
        return jsonify({"error": "The uploaded file(s) exceed the maximum allowed size."}), 413

    @app.errorhandler(404)
    def handle_not_found(_exc):
        return jsonify({"error": "The requested resource was not found."}), 404

    @app.errorhandler(500)
    def handle_server_error(exc):
        logger.error("Unhandled server error: %s", exc)
        return jsonify({"error": "An unexpected server error occurred."}), 500


if __name__ == "__main__":
    import os

    application = create_app()
    port = int(os.environ.get("PORT", "5000"))
    application.run(host="127.0.0.1", port=port, debug=application.debug, use_reloader=False)
