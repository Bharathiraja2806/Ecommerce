from flask import Flask
from flask_login import current_user

from .extensions import db, migrate, login_manager, csrf
from .config import config_by_name
from .cli import register_cli


def create_app(config_name: str = "development") -> Flask:
    """Application factory for configuring and returning a Flask app instance."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_by_name.get(config_name, config_by_name["development"]))

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"
    csrf.init_app(app)

    # Blueprints registered later to avoid circular imports
    from .auth.routes import auth_bp
    from .shop.routes import shop_bp
    from .admin.routes import admin_bp
    from .models import CartItem

    app.register_blueprint(auth_bp)
    app.register_blueprint(shop_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    register_cli(app)

    @app.context_processor
    def inject_globals():
        cart_count = 0
        if current_user.is_authenticated:
            cart_count = (
                db.session.query(db.func.coalesce(db.func.sum(CartItem.quantity), 0))
                .filter(CartItem.user_id == current_user.id)
                .scalar()
            ) or 0
        return {"cart_count": cart_count}

    return app

