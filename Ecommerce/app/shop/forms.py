from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Length, Regexp


class CheckoutForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=200)])
    address = TextAreaField("Shipping Address", validators=[DataRequired(), Length(max=500)])
    phone = StringField(
        "Phone Number",
        validators=[
            DataRequired(),
            Regexp(r"^[0-9+\- ]{7,15}$", message="Enter a valid phone number."),
        ],
    )
    submit = SubmitField("Proceed to Payment")

