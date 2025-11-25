import base64
import io
from decimal import Decimal
from typing import Optional, Tuple
from urllib.parse import quote_plus

import qrcode

try:
    import razorpay
    from razorpay.errors import RazorpayError
except ImportError:  # pragma: no cover - defensive fallback if dependency missing
    razorpay = None
    RazorpayError = Exception


class PaymentGatewayError(Exception):
    """Raised when the payment gateway call fails."""


class RazorpayGateway:
    def __init__(self, config: dict):
        self.key_id = config.get("RAZORPAY_KEY_ID")
        self.key_secret = config.get("RAZORPAY_KEY_SECRET")
        self.currency = config.get("PAYMENT_CURRENCY", "INR")
        self.upi_vpa = config.get("PAYMENT_UPI_VPA", "merchant@upi")
        self.upi_name = config.get("PAYMENT_UPI_NAME", "E-Shop")
        self.enabled = bool(self.key_id and self.key_secret and razorpay)
        self.client = razorpay.Client(auth=(self.key_id, self.key_secret)) if self.enabled else None

    def attach_payment_resources(self, order) -> None:
        """Create the Razorpay order and QR code for the given order."""
        amount_paise = int(Decimal(order.total_amount) * 100)
        if amount_paise <= 0:
            raise PaymentGatewayError("Order amount must be greater than zero.")

        if not self.enabled:
            # Fallback to static UPI QR payload
            order.qr_payload = self.build_upi_payload(order)
            return

        try:
            rp_order = self.client.order.create(
                {
                    "amount": amount_paise,
                    "currency": self.currency,
                    "receipt": f"order_{order.id}",
                    "payment_capture": 1,
                    "notes": {"order_id": str(order.id)},
                }
            )
            qr_code = self.client.qr_code.create(
                {
                    "type": "upi_qr",
                    "name": f"E-Shop Order {order.id}",
                    "usage": "single_use",
                    "fixed_amount": True,
                    "payment_amount": amount_paise,
                    "description": f"Payment for order {order.id}",
                    "notes": {"razorpay_order": rp_order["id"]},
                }
            )
        except RazorpayError as exc:  # pragma: no cover - network interaction
            raise PaymentGatewayError(str(exc)) from exc

        order.razorpay_order_id = rp_order["id"]
        order.razorpay_qr_id = qr_code.get("id")
        order.qr_image_url = qr_code.get("image_url")
        order.qr_payload = self.build_upi_payload(order)

    def check_payment(self, order) -> Tuple[bool, Optional[str]]:
        """Poll Razorpay for payment capture."""
        if not self.enabled or not order.razorpay_order_id:
            return False, None
        try:
            payload = self.client.order.payments(order.razorpay_order_id)
        except RazorpayError as exc:  # pragma: no cover
            raise PaymentGatewayError(str(exc)) from exc

        for payment in payload.get("items", []):
            if payment.get("status") == "captured":
                return True, payment.get("id")
        return False, None

    def build_upi_payload(self, order) -> str:
        params = {
            "pa": self.upi_vpa,
            "pn": self.upi_name,
            "am": f"{Decimal(order.total_amount):.2f}",
            "cu": self.currency,
            "tn": f"Order {order.id}",
        }
        if order.razorpay_order_id:
            params["tr"] = order.razorpay_order_id
        query = "&".join(f"{key}={quote_plus(str(value))}" for key, value in params.items())
        return f"upi://pay?{query}"

    @staticmethod
    def qr_data_uri(payload: str) -> Optional[str]:
        if not payload:
            return None
        qr = qrcode.QRCode(box_size=8, border=4)
        qr.add_data(payload)
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{encoded}"

