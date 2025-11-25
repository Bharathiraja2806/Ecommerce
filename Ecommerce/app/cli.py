import click
from flask.cli import with_appcontext

from .extensions import db
from .models import User, UserRole, Product

SAMPLE_PRODUCTS = [
    {
        "name": "AeroFlow Wireless Headphones",
        "description": "Hybrid noise-cancelling cans with 35-hour battery life and multipoint pairing.",
        "price": 12999.00,
        "image_url": "https://images.unsplash.com/photo-1511367466-95bf97d1a9ad",
        "stock": 25,
    },
    {
        "name": "Nordic Brew Coffee Kit",
        "description": "Pour-over starter kit with insulated carafe for café quality at home.",
        "price": 5999.00,
        "image_url": "https://images.unsplash.com/photo-1459257868276-5e65389e2722",
        "stock": 40,
    },
    {
        "name": "Summit Trail Backpack",
        "description": "26L water-resistant daypack with ventilated straps and laptop sleeve.",
        "price": 4499.00,
        "image_url": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee",
        "stock": 18,
    },
]


def register_cli(app):
    @app.cli.group()
    def seed():
        """Seed helpers."""

    @seed.command("demo")
    @with_appcontext
    def seed_demo():
        """Create an admin user and populate demo catalog."""
        admin_email = app.config.get("ADMIN_EMAIL", "admin@eshop.local")
        admin_password = app.config.get("ADMIN_PASSWORD", "admin123")

        admin = User.query.filter_by(email=admin_email).first()
        if not admin:
            admin = User(
                name="Store Admin",
                email=admin_email,
                role=UserRole.ADMIN,
            )
            admin.set_password(admin_password)
            db.session.add(admin)
            click.echo(f"Admin user created with email {admin_email} / password {admin_password}")
        else:
            click.echo("Admin user already exists.")

        if Product.query.count() == 0:
            for product_data in SAMPLE_PRODUCTS:
                product = Product(
                    name=product_data["name"],
                    description=product_data["description"],
                    price=product_data["price"],
                    image_url=f"{product_data['image_url']}?auto=format&fit=crop&w=900&q=80",
                    stock=product_data["stock"],
                )
                db.session.add(product)
            click.echo("Seeded sample products.")
        else:
            click.echo("Products already present; skipping seeding.")

        db.session.commit()

