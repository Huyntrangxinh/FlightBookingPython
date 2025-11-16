import datetime
from extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class User(UserMixin, db.Model):
    """User model for storing user details."""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(20))
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    
    # Relationships
    bookings = db.relationship('Booking', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.email}>'

class Airport(db.Model):
    """Airport model for storing airport details."""
    __tablename__ = 'airports'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(3), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    
    # Relationships
    departure_flights = db.relationship('Flight', foreign_keys='Flight.departure_airport_id', backref='departure_airport', lazy=True)
    arrival_flights = db.relationship('Flight', foreign_keys='Flight.arrival_airport_id', backref='arrival_airport', lazy=True)
    
    def __repr__(self):
        return f'<Airport {self.code}>'

class FareClass(db.Model):
    """FareClass model for storing fare classes."""
    __tablename__ = 'fare_classes'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    price_multiplier = db.Column(db.Float, default=1.0)  # Multiplier for base price
    
    # Relationships
    flight_fares = db.relationship('FlightFare', backref='fare_class', lazy=True)
    
    def __repr__(self):
        return f'<FareClass {self.name}>'

class Airline(db.Model):
    """Airline model for storing airline details."""
    __tablename__ = 'airlines'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(3), unique=True, nullable=False)
    logo_url = db.Column(db.String(255))
    
    # Relationships
    flights = db.relationship('Flight', backref='airline', lazy=True)
    
    def __repr__(self):
        return f'<Airline {self.code}>'

class Flight(db.Model):
    """Flight model for storing flight details."""
    __tablename__ = 'flights'
    
    id = db.Column(db.Integer, primary_key=True)
    flight_number = db.Column(db.String(10), nullable=False)
    departure_airport_id = db.Column(db.Integer, db.ForeignKey('airports.id'), nullable=False)
    arrival_airport_id = db.Column(db.Integer, db.ForeignKey('airports.id'), nullable=False)
    airline_id = db.Column(db.Integer, db.ForeignKey('airlines.id'), nullable=True)
    departure_time = db.Column(db.DateTime, nullable=False)
    arrival_time = db.Column(db.DateTime, nullable=False)
    base_price = db.Column(db.Float, nullable=False)
    total_seats = db.Column(db.Integer, nullable=False)
    aircraft_type = db.Column(db.String(50))
    
    # Relationships
    flight_fares = db.relationship('FlightFare', backref='flight', lazy=True)
    bookings = db.relationship('Booking', backref='flight', lazy=True)
    
    def available_seats(self, fare_class_id):
        """Calculate available seats for a specific fare class."""
        flight_fare = FlightFare.query.filter_by(flight_id=self.id, fare_class_id=fare_class_id).first()
        if not flight_fare:
            return 0
        
        # Count booked seats for this fare class
        booked = Booking.query.filter_by(
            flight_id=self.id, 
            fare_class_id=fare_class_id,
            status='confirmed'
        ).count()
        
        return flight_fare.seats_allocated - booked
    
    def __repr__(self):
        return f'<Flight {self.flight_number}>'

class FlightFare(db.Model):
    """FlightFare model for storing fare details for each flight."""
    __tablename__ = 'flight_fares'
    
    id = db.Column(db.Integer, primary_key=True)
    flight_id = db.Column(db.Integer, db.ForeignKey('flights.id'), nullable=False)
    fare_class_id = db.Column(db.Integer, db.ForeignKey('fare_classes.id'), nullable=False)
    price = db.Column(db.Float, nullable=False)  # Calculated price (base_price * multiplier)
    seats_allocated = db.Column(db.Integer, nullable=False)
    
    def __repr__(self):
        return f'<FlightFare {self.flight_id}-{self.fare_class_id}>'

class Booking(db.Model):
    """Booking model for storing booking details."""
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    booking_reference = db.Column(db.String(10), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    flight_id = db.Column(db.Integer, db.ForeignKey('flights.id'), nullable=False)
    fare_class_id = db.Column(db.Integer, db.ForeignKey('fare_classes.id'), nullable=False)
    seat_number = db.Column(db.String(5))
    booking_date = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, cancelled
    payment_status = db.Column(db.String(20), default='unpaid')  # unpaid, paid
    
    # Relationships
    fare_class = db.relationship('FareClass')
    
    def __repr__(self):
        return f'<Booking {self.booking_reference}>'

class Promotion(db.Model):
    """Promotion model for storing promotional codes."""
    __tablename__ = 'promotions'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    discount_percent = db.Column(db.Float, nullable=False)
    valid_from = db.Column(db.DateTime, nullable=False)
    valid_to = db.Column(db.DateTime, nullable=False)
    max_uses = db.Column(db.Integer, default=100)
    current_uses = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    def is_valid(self):
        now = datetime.datetime.now()
        return (self.is_active and 
                self.valid_from <= now <= self.valid_to and 
                self.current_uses < self.max_uses)
    
    def __repr__(self):
        return f'<Promotion {self.code}>'
