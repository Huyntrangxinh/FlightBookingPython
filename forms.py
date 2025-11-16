from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, SelectField, DateTimeField, FloatField, IntegerField, TextAreaField, HiddenField, RadioField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError
from datetime import datetime
from models import User, Airport, Flight, FareClass, Airline

class RegistrationForm(FlaskForm):
    """User registration form."""
    name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    phone = StringField('Phone Number', validators=[Length(max=20)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    role = SelectField('Role', choices=[('user', 'User'), ('admin', 'Administrator')], default='user')
    submit = SubmitField('Sign Up')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please choose a different one or login.')

class LoginForm(FlaskForm):
    """User login form."""
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')

class AdminLoginForm(FlaskForm):
    """Admin login form."""
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class FlightSearchForm(FlaskForm):
    """Flight search form."""
    trip_type = RadioField('Trip Type', choices=[('oneway', 'One Way'), ('roundtrip', 'Round Trip')], default='oneway')
    departure_airport = SelectField('From', validators=[DataRequired()], coerce=int)
    arrival_airport = SelectField('To', validators=[DataRequired()], coerce=int)
    departure_date = StringField('Departure Date', validators=[DataRequired()])
    return_date = StringField('Return Date')
    passengers = SelectField('Passengers', choices=[(str(i), str(i)) for i in range(1, 10)], default='1')
    fare_class = SelectField('Class', validators=[DataRequired()], coerce=int)
    submit = SubmitField('Search Flights')
    
    def __init__(self, *args, **kwargs):
        super(FlightSearchForm, self).__init__(*args, **kwargs)
        self.departure_airport.choices = [(a.id, f"{a.city} ({a.code})") for a in Airport.query.order_by(Airport.city).all()]
        self.arrival_airport.choices = [(a.id, f"{a.city} ({a.code})") for a in Airport.query.order_by(Airport.city).all()]
        self.fare_class.choices = [(f.id, f.name) for f in FareClass.query.all()]
    
    def validate_arrival_airport(self, arrival_airport):
        if self.departure_airport.data == arrival_airport.data:
            raise ValidationError('Departure and arrival airports cannot be the same.')

class BookingForm(FlaskForm):
    """Booking form."""
    flight_id = HiddenField('Flight ID', validators=[DataRequired()])
    fare_class_id = HiddenField('Fare Class ID', validators=[DataRequired()])
    seat_number = StringField('Seat Number')
    promo_code = StringField('Promotion Code')
    submit = SubmitField('Proceed to Payment')

class PaymentForm(FlaskForm):
    """Payment form."""
    booking_id = HiddenField('Booking ID', validators=[DataRequired()])
    card_number = StringField('Card Number', validators=[DataRequired(), Length(min=16, max=16)])
    card_holder = StringField('Card Holder Name', validators=[DataRequired()])
    expiry_date = StringField('Expiry Date (MM/YY)', validators=[DataRequired()])
    cvv = StringField('CVV', validators=[DataRequired(), Length(min=3, max=3)])
    submit = SubmitField('Pay Now')

class ProfileUpdateForm(FlaskForm):
    """Profile update form."""
    name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    phone = StringField('Phone Number', validators=[Length(max=20)])
    current_password = PasswordField('Current Password')
    new_password = PasswordField('New Password')
    confirm_new_password = PasswordField('Confirm New Password', validators=[EqualTo('new_password')])
    submit = SubmitField('Update Profile')

class AirportForm(FlaskForm):
    """Airport form."""
    code = StringField('Airport Code', validators=[DataRequired(), Length(min=3, max=3)])
    name = StringField('Airport Name', validators=[DataRequired()])
    city = StringField('City', validators=[DataRequired()])
    country = StringField('Country', validators=[DataRequired()])
    submit = SubmitField('Save Airport')

class FareClassForm(FlaskForm):
    """Fare class form."""
    name = StringField('Class Name', validators=[DataRequired()])
    description = TextAreaField('Description')
    price_multiplier = FloatField('Price Multiplier', validators=[DataRequired()])
    submit = SubmitField('Save Fare Class')

class AirlineForm(FlaskForm):
    """Airline form."""
    name = StringField('Airline Name', validators=[DataRequired()])
    code = StringField('Airline Code', validators=[DataRequired(), Length(min=2, max=3)])
    logo_url = StringField('Logo URL')
    submit = SubmitField('Save Airline')

class FlightForm(FlaskForm):
    """Flight form."""
    flight_number = StringField('Flight Number', validators=[DataRequired()])
    departure_airport_id = SelectField('Departure Airport', validators=[DataRequired()], coerce=int)
    arrival_airport_id = SelectField('Arrival Airport', validators=[DataRequired()], coerce=int)
    airline_id = SelectField('Airline', validators=[DataRequired()], coerce=int)
    departure_time = StringField('Departure Time', validators=[DataRequired()])
    arrival_time = StringField('Arrival Time', validators=[DataRequired()])
    base_price = FloatField('Base Price', validators=[DataRequired()])
    total_seats = IntegerField('Total Seats', validators=[DataRequired()])
    aircraft_type = StringField('Aircraft Type')
    submit = SubmitField('Save Flight')
    
    def __init__(self, *args, **kwargs):
        super(FlightForm, self).__init__(*args, **kwargs)
        self.departure_airport_id.choices = [(a.id, f"{a.city} ({a.code})") for a in Airport.query.order_by(Airport.city).all()]
        self.arrival_airport_id.choices = [(a.id, f"{a.city} ({a.code})") for a in Airport.query.order_by(Airport.city).all()]
        self.airline_id.choices = [(a.id, a.name) for a in Airline.query.order_by(Airline.name).all()]
    
    def validate_arrival_airport_id(self, arrival_airport_id):
        if self.departure_airport_id.data == arrival_airport_id.data:
            raise ValidationError('Departure and arrival airports cannot be the same.')

class FlightFareForm(FlaskForm):
    """Flight fare form."""
    flight_id = HiddenField('Flight ID', validators=[DataRequired()])
    fare_class_id = SelectField('Fare Class', validators=[DataRequired()], coerce=int)
    price = FloatField('Price', validators=[DataRequired()])
    seats_allocated = IntegerField('Seats Allocated', validators=[DataRequired()])
    submit = SubmitField('Save Fare')
    
    def __init__(self, *args, **kwargs):
        super(FlightFareForm, self).__init__(*args, **kwargs)
        self.fare_class_id.choices = [(f.id, f.name) for f in FareClass.query.all()]

class PromotionForm(FlaskForm):
    """Promotion form."""
    code = StringField('Promotion Code', validators=[DataRequired()])
    discount_percent = FloatField('Discount Percentage', validators=[DataRequired()])
    valid_from = StringField('Valid From', validators=[DataRequired()])
    valid_to = StringField('Valid To', validators=[DataRequired()])
    max_uses = IntegerField('Maximum Uses', validators=[DataRequired()])
    is_active = BooleanField('Is Active', default=True)
    submit = SubmitField('Save Promotion')
