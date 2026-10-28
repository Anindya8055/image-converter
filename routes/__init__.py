"""Blueprint registration for the application."""
from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    from routes.api import api_bp
    from routes.convert import convert_bp
    from routes.download import download_bp
    from routes.progress import progress_bp
    from routes.upload import upload_bp

    app.register_blueprint(upload_bp, url_prefix="/api")
    app.register_blueprint(convert_bp, url_prefix="/api")
    app.register_blueprint(download_bp, url_prefix="/api")
    app.register_blueprint(progress_bp, url_prefix="/api")
    app.register_blueprint(api_bp, url_prefix="/api")
