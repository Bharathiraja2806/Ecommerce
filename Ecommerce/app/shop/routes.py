from datetime import datetime
from decimal import Decimal

from flask import render_template, redirect, url_for, flash, request, jsonify, abort, current_app
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload

from . import shop_bp
from .forms import CheckoutForm
from ..extensions import db
from ..models import Product, CartItem, Order, OrderItem, OrderStatus
from ..payments.gateway import RazorpayGateway, PaymentGatewayError


def _cart_items(user_id: int):
    return (
        CartItem.query.filter_by(user_id=user_id)
        .options(joinedload(CartItem.product))
        .all()
    )


def _cart_total(cart_items) -> Decimal:
    total = Decimal("0.00")
    for item in cart_items:
        total += item.product.price * item.quantity
    return total


def _qr_source(order) -> str | None:
    if order.qr_image_url:
        return order.qr_image_url
    if order.qr_payload:
        return RazorpayGateway.qr_data_uri(order.qr_payload)
    return None


@shop_bp.route("/")
def home():
    featured_products = (
        Product.query.filter_by(is_active=True).order_by(Product.created_at.desc()).limit(6).all()
    )
    return render_template("shop/home.html", featured_products=featured_products)


@shop_bp.route("/catalog")
def catalog():
    products = Product.query.filter_by(is_active=True).order_by(Product.created_at.desc()).all()
    return render_template("shop/catalog.html", products=products)


@shop_bp.route("/products/<int:product_id>")
def product_detail(product_id: int):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    return render_template("shop/product_detail.html", product=product)


@shop_bp.route("/cart")
@login_required
def cart():
    items = _cart_items(current_user.id)
    total = _cart_total(items)
    return render_template("shop/cart.html", cart_items=items, cart_total=total)


@shop_bp.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required
def add_to_cart(product_id: int):
    product = Product.query.filter_by(id=product_id, is_active=True).first_or_404()
    cart_item = CartItem.query.filter_by(user_id=current_user.id, product_id=product.id).first()
    if cart_item:
        cart_item.quantity += 1
    else:
        cart_item = CartItem(user_id=current_user.id, product_id=product.id, quantity=1)
        db.session.add(cart_item)
    db.session.commit()
    flash(f"{product.name} added to cart.", "success")
    return redirect(request.referrer or url_for("shop.catalog"))


@shop_bp.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def update_cart_item(item_id: int):
    cart_item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    try:
        quantity = int(request.form.get("quantity", 1))
    except ValueError:
        quantity = 1

    if quantity <= 0:
        db.session.delete(cart_item)
        flash("Item removed from cart.", "info")
    else:
        cart_item.quantity = quantity
        flash("Cart updated.", "success")
    db.session.commit()
    return redirect(url_for("shop.cart"))


@shop_bp.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def remove_cart_item(item_id: int):
    cart_item = CartItem.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(cart_item)
    db.session.commit()
    flash("Item removed.", "info")
    return redirect(url_for("shop.cart"))


@shop_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items = _cart_items(current_user.id)
    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("shop.catalog"))

    form = CheckoutForm()
    if request.method == "GET":
        form.full_name.data = current_user.name

    total = _cart_total(items)
    if form.validate_on_submit():
        order = Order(
            user=current_user,
            status=OrderStatus.PENDING_PAYMENT,
            total_amount=total,
            shipping_name=form.full_name.data.strip(),
            shipping_address=form.address.data.strip(),
            shipping_phone=form.phone.data.strip(),
        )
        db.session.add(order)
        for item in items:
            order_item = OrderItem(
                order=order,
                product=item.product,
                quantity=item.quantity,
                unit_price=item.product.price,
            )
            db.session.add(order_item)
            db.session.delete(item)
        db.session.commit()

        gateway = RazorpayGateway(current_app.config)
        try:
            gateway.attach_payment_resources(order)
        except PaymentGatewayError as exc:
            current_app.logger.error("Payment gateway error: %s", exc)
            order.qr_payload = gateway.build_upi_payload(order)
            flash("Razorpay is unavailable. Use the offline QR shown on the next screen.", "warning")
        finally:
            db.session.commit()

        flash("Order created. Continue to payment.", "success")
        return redirect(url_for("shop.payment_pending", order_id=order.id))

    return render_template("shop/checkout.html", form=form, cart_items=items, cart_total=total)


@shop_bp.route("/payment/<int:order_id>")
@login_required
def payment_pending(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    if order.status == OrderStatus.PAID:
        return redirect(url_for("shop.order_summary", order_id=order.id))

    gateway = RazorpayGateway(current_app.config)
    qr_source = _qr_source(order)
    poll_seconds = current_app.config.get("PAYMENT_POLL_SECONDS", 5)
    manual_confirm_allowed = not (gateway.enabled and order.razorpay_order_id)
    return render_template(
        "shop/payment_pending.html",
        order=order,
        qr_source=qr_source,
        gateway_enabled=gateway.enabled and bool(order.razorpay_order_id),
        poll_seconds=poll_seconds,
        manual_confirm_allowed=manual_confirm_allowed,
    )


@shop_bp.route("/payment/<int:order_id>/status")
@login_required
def payment_status(order_id: int):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    if order.status == OrderStatus.PAID:
        return jsonify({"status": "paid", "redirect_url": url_for("shop.order_summary", order_id=order.id)})

    gateway = RazorpayGateway(current_app.config)
    if gateway.enabled and order.razorpay_order_id:
        try:
            paid, reference = gateway.check_payment(order)
        except PaymentGatewayError as exc:
            current_app.logger.error("Payment poll failed: %s", exc)
            return jsonify({"status": "error", "message": str(exc)}), 502
        if paid:
            order.status = OrderStatus.PAID
            order.payment_reference = reference
            order.paid_at = datetime.utcnow()
            db.session.commit()
            return jsonify({"status": "paid", "redirect_url": url_for("shop.order_summary", order_id=order.id)})

    return jsonify({"status": "pending"})


@shop_bp.route("/payment/<int:order_id>/confirm", methods=["POST"])
@login_required
def confirm_payment(order_id: int):
    gateway = RazorpayGateway(current_app.config)
    if gateway.enabled:
        abort(400, description="Manual confirmation is disabled when Razorpay is configured.")

    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    if order.status != OrderStatus.PAID:
        order.status = OrderStatus.PAID
        order.payment_reference = f"MANUAL-{order.id}-{int(datetime.utcnow().timestamp())}"
        order.paid_at = datetime.utcnow()
        db.session.commit()
    flash("Payment marked as received.", "success")
    return redirect(url_for("shop.order_summary", order_id=order.id))


@shop_bp.route("/orders/<int:order_id>")
@login_required
def order_summary(order_id: int):
    order = (
        Order.query.options(joinedload(Order.items).joinedload(OrderItem.product))
        .filter_by(id=order_id, user_id=current_user.id)
        .first_or_404()
    )
    return render_template("shop/order_detail.html", order=order)

