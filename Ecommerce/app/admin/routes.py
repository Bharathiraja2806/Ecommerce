from flask import render_template, redirect, url_for, flash
from flask_login import login_required

from . import admin_bp
from .forms import ProductForm
from ..decorators import admin_required
from ..extensions import db
from ..models import Product


@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    products = Product.query.order_by(Product.created_at.desc()).all()
    return render_template("admin/dashboard.html", products=products)


@admin_bp.route("/products/new", methods=["GET", "POST"])
@login_required
@admin_required
def create_product():
    form = ProductForm()
    if form.validate_on_submit():
        product = Product(
            name=form.name.data.strip(),
            description=form.description.data.strip(),
            price=form.price_as_decimal(),
            image_url=form.image_url.data.strip(),
            stock=form.stock.data,
            is_active=form.is_active.data,
        )
        db.session.add(product)
        db.session.commit()
        flash("Product created.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/product_form.html", form=form, heading="Add Product")


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_product(product_id: int):
    product = Product.query.get_or_404(product_id)
    form = ProductForm(obj=product)
    if form.validate_on_submit():
        form.populate_obj(product)
        product.price = form.price_as_decimal()
        db.session.commit()
        flash("Product updated.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template(
        "admin/product_form.html",
        form=form,
        heading=f"Edit {product.name}",
        product=product,
    )


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_product(product_id: int):
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash("Product deleted.", "info")
    return redirect(url_for("admin.dashboard"))

