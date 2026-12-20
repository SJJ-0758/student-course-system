"""学生选课系统 Flask 应用工厂。"""

from __future__ import annotations

import os

from flask import Flask, g, render_template

from . import auth as auth_module
from . import db

__all__ = ["create_app"]


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SCS_SECRET_KEY") or "dev-secret-key-change-in-production",
        DATABASE=os.environ.get("SCS_DATABASE")
        or os.path.join(app.instance_path, "scs.sqlite3"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,
    )
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)
    db.init_database(app)

    from .routes import admin_bp, auth_bp, student_bp, teacher_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(admin_bp)

    app.before_request(auth_module.load_logged_in_user)

    @app.context_processor
    def inject_globals():
        return {
            "role_labels": auth_module.ROLE_LABELS,
            "role_label": lambda role: auth_module.ROLE_LABELS.get(role, role),
            "g": g,
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error.html", code=403, message="无权访问该页面。"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", code=404, message="页面或资源不存在。"), 404

    return app
