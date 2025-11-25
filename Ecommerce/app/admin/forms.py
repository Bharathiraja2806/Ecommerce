from decimal import Decimal

from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, DecimalField, IntegerField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, URL


class ProductForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Description", validators=[DataRequired(), Length(max=1000)])
    price = DecimalField(
        "Price (₹)",
        validators=[DataRequired(), NumberRange(min=0)],
        places=2,
        rounding=None,
    )
    image_url = StringField("Image URL", validators=[DataRequired(), URL(require_tld=True, message="Enter a valid image URL.")])
    stock = IntegerField("Stock", validators=[DataRequired(), NumberRange(min=0)])
    is_active = BooleanField("Visible in catalog", default=True)
    submit = SubmitField("Save Product")

    def price_as_decimal(self) -> Decimal:
        return Decimal(str(self.price.data))

