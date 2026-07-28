import os

from flask import Flask

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app():
    app = Flask(
        __name__,
        template_folder="views",
        static_folder="static",
    )
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25MB uploads

    from .routes.clients import bp as clients_bp
    from .routes.brand import bp as brand_bp
    from .routes.samples import bp as samples_bp
    from .routes.generate import bp as generate_bp

    app.register_blueprint(clients_bp)
    app.register_blueprint(brand_bp)
    app.register_blueprint(samples_bp)
    app.register_blueprint(generate_bp)

    return app
