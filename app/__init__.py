import os

from flask import Flask

from app.db import db

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app():
    app = Flask(
        __name__,
        template_folder="views",
        static_folder="static",
    )
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25MB uploads
    app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "dev-only-insecure-key")

    db_url = os.environ.get("DATABASE_URL", "")
    if db_url.startswith("postgres://"):
        # Railway/Heroku-style addons emit the legacy scheme; modern SQLAlchemy rejects it.
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    from flask_migrate import Migrate
    Migrate(app, db)

    from .routes.clients import bp as clients_bp
    from .routes.brand import bp as brand_bp
    from .routes.samples import bp as samples_bp
    from .routes.generate import bp as generate_bp
    from .routes.drive import bp as drive_bp
    from .routes.workspace import bp as workspace_bp
    from .routes.canva import bp as canva_bp

    for blueprint in (clients_bp, brand_bp, samples_bp, generate_bp, drive_bp, workspace_bp, canva_bp):
        app.register_blueprint(blueprint)

    return app
