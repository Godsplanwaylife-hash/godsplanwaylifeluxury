import re
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, SelectField, PasswordField, BooleanField, SubmitField, TextAreaField, IntegerField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, InputRequired, NumberRange, Optional

IMAGE_TYPES = ['jpg', 'jpeg', 'png', 'webp', 'gif']


def validate_password_strength(form, field):
    password = field.data or ''

    if not re.search(r'[A-Z]', password):
        raise ValidationError('Password must contain at least one uppercase letter.')
    if not re.search(r'[0-9]', password):
        raise ValidationError('Password must contain one digit.')
    if not re.search(r'[@#$%^&*!?_\-]', password):
        raise ValidationError('Password must contain at least one special character (@#$%^&*!?_-).')


class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=30)])
    email = StringField('Gmail', validators=[DataRequired(), Email()])
    gender = SelectField('Gender', choices=[('Male', 'Male'), ('Female', 'Female')], validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=8, max=15, message='Password must be 8 to 15 characters.'), validate_password_strength])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match.')])
    submit = SubmitField('Create account')


class VerifyForm(FlaskForm):
    code = StringField('Verification code', validators=[DataRequired(), Length(min=6, max=6, message='Enter the 6 digit code.')])
    submit = SubmitField('Verify')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')


class ForgotForm(FlaskForm):
    email = StringField('Gmail', validators=[DataRequired(), Email()])
    submit = SubmitField('Send reset code')


class ResetForm(FlaskForm):
    code = StringField('Reset code', validators=[DataRequired(), Length(min=6, max=6, message='Enter the 6 digit code.')])
    password = PasswordField('New password', validators=[DataRequired(), Length(min=8, max=15, message='Password must be 8 to 15 characters.'), validate_password_strength])
    confirm_password = PasswordField('Confirm new password', validators=[DataRequired(), EqualTo('password', message='Passwords must match.')])
    submit = SubmitField('Change password')


class CheckoutForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField("Email Address", validators=[DataRequired(), Email()])
    address = TextAreaField("Delivery Address", validators=[DataRequired(), Length(min=5, max=300)])
    submit = SubmitField("Place Order")


class PhotoMixin:
    photo1 = FileField('Photo 1', validators=[FileAllowed(IMAGE_TYPES, 'Images only.')])
    photo2 = FileField('Photo 2', validators=[FileAllowed(IMAGE_TYPES, 'Images only.')])
    photo3 = FileField('Photo 3', validators=[FileAllowed(IMAGE_TYPES, 'Images only.')])
    remove1 = BooleanField('Remove')
    remove2 = BooleanField('Remove')
    remove3 = BooleanField('Remove')


class ProductForm(PhotoMixin, FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(max=120)])
    price = IntegerField('Price (₦)', validators=[InputRequired(), NumberRange(min=1)])
    old_price = IntegerField('Old price (₦)', validators=[Optional(), NumberRange(min=1)])
    qty = IntegerField('Quantity in stock', validators=[InputRequired(), NumberRange(min=0)])
    description = TextAreaField('Description', validators=[DataRequired()])
    button = StringField('Button text', default='Add to cart', validators=[DataRequired(), Length(max=40)])
    submit = SubmitField('Save product')


class UnreleasedForm(PhotoMixin, FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(max=120)])
    price = IntegerField('Price ($)', validators=[InputRequired(), NumberRange(min=1)])
    qty = IntegerField('Quantity available', validators=[InputRequired(), NumberRange(min=0)])
    description = TextAreaField('Description', validators=[DataRequired()])
    button = StringField('Button text', default='Pre Order', validators=[DataRequired(), Length(max=40)])
    submit = SubmitField('Save item')


class DeleteForm(FlaskForm):
    submit = SubmitField('Delete')


class ActionForm(FlaskForm):
    """Empty form: only carries the security token for the Confirm payment / Delivered buttons."""
    submit = SubmitField('Go')