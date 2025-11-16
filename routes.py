from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session
from flask_login import login_user, current_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from sqlalchemy import or_, and_
import json

from extensions import db
from models import User, Airport, FareClass, Flight, FlightFare, Booking, Promotion, Airline
from forms import (RegistrationForm, LoginForm, AdminLoginForm, FlightSearchForm, 
                  BookingForm, PaymentForm, ProfileUpdateForm, AirportForm, 
                  FareClassForm, FlightForm, FlightFareForm, PromotionForm, AirlineForm)
from utils import generate_booking_reference, send_confirmation_email, apply_promotion, get_analytics_data

# Create blueprints
main_bp = Blueprint('main', __name__)
admin_bp = Blueprint('admin', __name__)

# Main routes
@main_bp.route('/')
def index():
    """Home page with flight search form."""
    # Get some featured destinations
    featured_flights = Flight.query.join(
        Airport, Airport.id == Flight.arrival_airport_id
    ).filter(
        Flight.departure_time > datetime.utcnow()
    ).limit(6).all()
    
    form = FlightSearchForm()
    
    return render_template('index.html', form=form, featured_flights=featured_flights)

@main_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    
    if form.validate_on_submit():
        user = User(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            is_admin=form.role.data == 'admin'
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Your account has been created! You can now log in.', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html', form=form)

@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login page."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('main.index'))
        else:
            flash('Login unsuccessful. Please check email and password.', 'danger')
    
    return render_template('login.html', form=form)

@main_bp.route('/logout')
def logout():
    """User logout."""
    logout_user()
    return redirect(url_for('main.index'))

@main_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page."""
    form = ProfileUpdateForm()
    
    if form.validate_on_submit():
        # Check current password if provided
        if form.current_password.data:
            if not current_user.check_password(form.current_password.data):
                flash('Current password is incorrect.', 'danger')
                return render_template('profile.html', form=form)
            
            # Update password if new one provided
            if form.new_password.data:
                current_user.set_password(form.new_password.data)
        
        # Update user details
        current_user.name = form.name.data
        current_user.email = form.email.data
        current_user.phone = form.phone.data
        
        db.session.commit()
        flash('Your profile has been updated!', 'success')
        return redirect(url_for('main.profile'))
    
    # Pre-populate form with current user data
    elif request.method == 'GET':
        form.name.data = current_user.name
        form.email.data = current_user.email
        form.phone.data = current_user.phone
    
    return render_template('profile.html', form=form)

@main_bp.route('/search', methods=['GET', 'POST'])
def search():
    """Flight search results page."""
    form = FlightSearchForm()
    
    if form.validate_on_submit():
        # Convert string date to datetime
        departure_date = datetime.strptime(form.departure_date.data, '%Y-%m-%d')
        
        # Search outbound flights based on criteria
        outbound_flights = Flight.query.filter(
            Flight.departure_airport_id == form.departure_airport.data,
            Flight.arrival_airport_id == form.arrival_airport.data,
            Flight.departure_time >= departure_date,
            Flight.departure_time < departure_date.replace(hour=23, minute=59, second=59)
        ).all()
        
        # Initialize return flights list
        return_flights = []
        
        # If round trip and return date is provided, search for return flights
        if form.trip_type.data == 'roundtrip' and form.return_date.data:
            return_date = datetime.strptime(form.return_date.data, '%Y-%m-%d')
            
            return_flights = Flight.query.filter(
                Flight.departure_airport_id == form.arrival_airport.data,  # Swap departure and arrival
                Flight.arrival_airport_id == form.departure_airport.data,
                Flight.departure_time >= return_date,
                Flight.departure_time < return_date.replace(hour=23, minute=59, second=59)
            ).all()
        
        # Get fare class
        fare_class = FareClass.query.get(form.fare_class.data)
        
        # Store search parameters in session
        session['search_params'] = {
            'trip_type': form.trip_type.data,
            'departure_airport': form.departure_airport.data,
            'arrival_airport': form.arrival_airport.data,
            'departure_date': form.departure_date.data,
            'return_date': form.return_date.data if form.trip_type.data == 'roundtrip' else None,
            'passengers': form.passengers.data,
            'fare_class': form.fare_class.data
        }
        
        return render_template('search.html', 
                              outbound_flights=outbound_flights, 
                              return_flights=return_flights, 
                              trip_type=form.trip_type.data,
                              fare_class=fare_class, 
                              form=form)
    
    # Handle GET request with manual parameters
    elif request.method == 'GET' and all(k in request.args for k in ['from', 'to', 'date', 'class']):
        # Pre-populate form with GET parameters
        form.departure_airport.data = int(request.args.get('from'))
        form.arrival_airport.data = int(request.args.get('to'))
        form.departure_date.data = request.args.get('date')
        form.fare_class.data = int(request.args.get('class'))
        form.passengers.data = request.args.get('passengers', '1')
        form.trip_type.data = request.args.get('trip_type', 'oneway')
        
        # For round trips with return date
        if form.trip_type.data == 'roundtrip' and 'return_date' in request.args:
            form.return_date.data = request.args.get('return_date')
        
        # Convert string date to datetime
        departure_date = datetime.strptime(form.departure_date.data, '%Y-%m-%d')
        
        # Search outbound flights based on criteria
        outbound_flights = Flight.query.filter(
            Flight.departure_airport_id == form.departure_airport.data,
            Flight.arrival_airport_id == form.arrival_airport.data,
            Flight.departure_time >= departure_date,
            Flight.departure_time < departure_date.replace(hour=23, minute=59, second=59)
        ).all()
        
        # Initialize return flights list
        return_flights = []
        
        # If round trip and return date is provided, search for return flights
        if form.trip_type.data == 'roundtrip' and form.return_date.data:
            return_date = datetime.strptime(form.return_date.data, '%Y-%m-%d')
            
            return_flights = Flight.query.filter(
                Flight.departure_airport_id == form.arrival_airport.data,  # Swap departure and arrival
                Flight.arrival_airport_id == form.departure_airport.data,
                Flight.departure_time >= return_date,
                Flight.departure_time < return_date.replace(hour=23, minute=59, second=59)
            ).all()
        
        # Get fare class
        fare_class = FareClass.query.get(form.fare_class.data)
        
        # Store search parameters in session
        session['search_params'] = {
            'trip_type': form.trip_type.data,
            'departure_airport': form.departure_airport.data,
            'arrival_airport': form.arrival_airport.data,
            'departure_date': form.departure_date.data,
            'return_date': form.return_date.data if form.trip_type.data == 'roundtrip' else None,
            'passengers': form.passengers.data,
            'fare_class': form.fare_class.data
        }
        
        return render_template('search.html', 
                              outbound_flights=outbound_flights, 
                              return_flights=return_flights, 
                              trip_type=form.trip_type.data,
                              fare_class=fare_class, 
                              form=form)
    
    return redirect(url_for('main.index'))

@main_bp.route('/booking/<int:flight_id>/<int:fare_class_id>', methods=['GET', 'POST'])
@login_required
def booking(flight_id, fare_class_id):
    """Booking page for selecting seats."""
    flight = Flight.query.get_or_404(flight_id)
    fare_class = FareClass.query.get_or_404(fare_class_id)
    
    # Check if the flight has available seats for this fare class
    flight_fare = FlightFare.query.filter_by(flight_id=flight_id, fare_class_id=fare_class_id).first()
    
    if not flight_fare:
        flash('This fare class is not available for this flight.', 'danger')
        return redirect(url_for('main.search'))
    
    available_seats = flight.available_seats(fare_class_id)
    
    if available_seats <= 0:
        flash('Sorry, there are no available seats for this fare class.', 'danger')
        return redirect(url_for('main.search'))
    
    form = BookingForm()
    
    # Check if it's a Business class (will allow seat selection)
    allow_seat_selection = fare_class.name.lower() == 'business'
    
    # Get booked seats for this flight
    booked_seats = []
    if allow_seat_selection:
        # Query all confirmed bookings for this flight with business class that have seat numbers
        bookings = Booking.query.filter_by(
            flight_id=flight_id,
            fare_class_id=fare_class_id,
            status='confirmed'
        ).filter(Booking.seat_number.isnot(None)).all()
        
        booked_seats = [b.seat_number for b in bookings if b.seat_number]
    
    if form.validate_on_submit():
        # Only Business class passengers can select seats
        seat_number = None
        if allow_seat_selection:
            seat_number = form.seat_number.data
        
        # Create booking
        booking = Booking(
            booking_reference=generate_booking_reference(),
            user_id=current_user.id,
            flight_id=flight_id,
            fare_class_id=fare_class_id,
            seat_number=seat_number,
            status='pending'
        )
        
        db.session.add(booking)
        db.session.commit()
        
        # Calculate price
        price = flight.base_price * fare_class.price_multiplier
        
        # Apply promotion if provided
        if form.promo_code.data:
            discounted_price, promotion = apply_promotion(price, form.promo_code.data)
            if promotion:
                price = discounted_price
                flash(f'Promotion {promotion.code} applied! You saved {promotion.discount_percent}%.', 'success')
            else:
                flash('Invalid or expired promotion code.', 'warning')
        
        # Store booking details in session for payment
        session['booking'] = {
            'id': booking.id,
            'reference': booking.booking_reference,
            'price': price
        }
        
        return redirect(url_for('main.payment'))
    
    # Pre-populate form
    form.flight_id.data = flight_id
    form.fare_class_id.data = fare_class_id
    
    # booked_seats already populated above when we checked allow_seat_selection
    
    return render_template(
        'booking.html', 
        form=form, 
        flight=flight, 
        fare_class=fare_class,
        flight_fare=flight_fare,
        available_seats=available_seats,
        booked_seats=booked_seats
    )

@main_bp.route('/payment', methods=['GET', 'POST'])
@login_required
def payment():
    """Payment page."""
    # Check if booking exists in session
    if 'booking' not in session:
        flash('No booking found. Please search for flights first.', 'danger')
        return redirect(url_for('main.index'))
    
    booking_id = session['booking']['id']
    booking = Booking.query.get_or_404(booking_id)
    
    # Ensure booking belongs to current user
    if booking.user_id != current_user.id:
        flash('Unauthorized access to booking.', 'danger')
        return redirect(url_for('main.index'))
    
    form = PaymentForm()
    
    if form.validate_on_submit():
        # Update booking status
        booking.status = 'confirmed'
        booking.payment_status = 'paid'
        db.session.commit()
        
        # Send confirmation email
        send_confirmation_email(current_user, booking)
        
        # Clear booking from session
        session.pop('booking', None)
        
        flash('Payment successful! Your booking has been confirmed.', 'success')
        return redirect(url_for('main.confirmation', reference=booking.booking_reference))
    
    # Pre-populate form
    form.booking_id.data = booking_id
    
    # Get flight and fare class details
    flight = Flight.query.get(booking.flight_id)
    fare_class = FareClass.query.get(booking.fare_class_id)
    
    return render_template(
        'payment.html', 
        form=form, 
        booking=booking,
        flight=flight,
        fare_class=fare_class,
        price=session['booking']['price']
    )

@main_bp.route('/confirmation/<reference>')
@login_required
def confirmation(reference):
    """Booking confirmation page."""
    booking = Booking.query.filter_by(booking_reference=reference).first_or_404()
    
    # Ensure booking belongs to current user
    if booking.user_id != current_user.id:
        flash('Unauthorized access to booking.', 'danger')
        return redirect(url_for('main.index'))
    
    # Get flight and fare class details
    flight = Flight.query.get(booking.flight_id)
    fare_class = FareClass.query.get(booking.fare_class_id)
    
    return render_template(
        'confirmation.html',
        booking=booking,
        flight=flight,
        fare_class=fare_class
    )

@main_bp.route('/my-bookings')
@login_required
def my_bookings():
    """User's bookings page."""
    bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.booking_date.desc()).all()
    
    # Get current time for comparing with flight times
    now = datetime.utcnow()
    
    # Get flight and fare class details for each booking
    booking_details = []
    for booking in bookings:
        flight = Flight.query.get(booking.flight_id)
        fare_class = FareClass.query.get(booking.fare_class_id)
        
        booking_details.append({
            'booking': booking,
            'flight': flight,
            'fare_class': fare_class
        })
    
    return render_template('my_bookings.html', booking_details=booking_details, now=now)

@main_bp.route('/cancel-booking/<int:booking_id>', methods=['POST'])
@login_required
def cancel_booking(booking_id):
    """Cancel a booking."""
    booking = Booking.query.get_or_404(booking_id)
    
    # Ensure booking belongs to current user
    if booking.user_id != current_user.id:
        flash('Unauthorized access to booking.', 'danger')
        return redirect(url_for('main.my_bookings'))
    
    # Update booking status
    booking.status = 'cancelled'
    db.session.commit()
    
    flash('Your booking has been cancelled.', 'success')
    return redirect(url_for('main.my_bookings'))

# Admin routes
@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page."""
    if current_user.is_authenticated and current_user.is_admin:
        return redirect(url_for('admin.dashboard'))
    
    form = AdminLoginForm()
    
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        
        if user and user.check_password(form.password.data) and user.is_admin:
            login_user(user)
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Login unsuccessful. Please check email and password or admin rights.', 'danger')
    
    return render_template('admin/login.html', form=form)

@admin_bp.route('/logout')
def logout():
    """Admin logout."""
    logout_user()
    return redirect(url_for('admin.login'))

@admin_bp.route('/')
@login_required
def dashboard():
    """Admin dashboard page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    # Get analytics data
    analytics = get_analytics_data()
    
    # Recent bookings
    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(10).all()
    
    # Count data
    user_count = User.query.filter_by(is_admin=False).count()
    flight_count = Flight.query.count()
    booking_count = Booking.query.filter_by(status='confirmed').count()
    
    # Queries for use in template
    user_query = User.query
    flight_query = Flight.query
    airport_query = Airport.query
    fare_class_query = FareClass.query
    
    return render_template(
        'admin/dashboard.html',
        analytics=analytics,
        recent_bookings=recent_bookings,
        user_count=user_count,
        flight_count=flight_count,
        booking_count=booking_count,
        user_query=user_query,
        flight_query=flight_query,
        airport_query=airport_query,
        fare_class_query=fare_class_query
    )

@admin_bp.route('/users')
@login_required
def users():
    """Admin users management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    users = User.query.filter_by(is_admin=False).all()
    return render_template('admin/users.html', users=users)

@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
def add_user():
    """Add new user."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    
    if form.validate_on_submit():
        user = User(
            name=form.name.data,
            email=form.email.data,
            phone=form.phone.data,
            is_admin=form.role.data == 'admin'
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.commit()
        
        flash('User has been added!', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/add_user.html', form=form)

@admin_bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    """Edit user."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(user_id)
    form = ProfileUpdateForm()
    
    if form.validate_on_submit():
        # Update password if provided
        if form.new_password.data:
            user.set_password(form.new_password.data)
        
        # Update user details
        user.name = form.name.data
        user.email = form.email.data
        user.phone = form.phone.data
        
        db.session.commit()
        flash('User has been updated!', 'success')
        return redirect(url_for('admin.users'))
    
    # Pre-populate form with user data
    elif request.method == 'GET':
        form.name.data = user.name
        form.email.data = user.email
        form.phone.data = user.phone
    
    return render_template('admin/edit_user.html', form=form, user=user)

@admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    """Delete user."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    user = User.query.get_or_404(user_id)
    
    # Delete associated bookings
    Booking.query.filter_by(user_id=user.id).delete()
    
    # Delete user
    db.session.delete(user)
    db.session.commit()
    
    flash('User has been deleted!', 'success')
    return redirect(url_for('admin.users'))

@admin_bp.route('/flights')
@login_required
def flights():
    """Admin flights management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flights = Flight.query.all()
    return render_template('admin/flights.html', flights=flights)

@admin_bp.route('/airlines')
@login_required
def airlines():
    """Airlines management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airlines = Airline.query.all()
    return render_template('admin/airlines.html', airlines=airlines)

@admin_bp.route('/airlines/add', methods=['GET', 'POST'])
@login_required
def add_airline():
    """Add new airline."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = AirlineForm()
    
    if form.validate_on_submit():
        airline = Airline(
            name=form.name.data,
            code=form.code.data.upper(),
            logo_url=form.logo_url.data
        )
        
        db.session.add(airline)
        db.session.commit()
        
        flash('Airline has been added!', 'success')
        return redirect(url_for('admin.airlines'))
    
    return render_template('admin/add_airline.html', form=form)

@admin_bp.route('/airlines/edit/<int:airline_id>', methods=['GET', 'POST'])
@login_required
def edit_airline(airline_id):
    """Edit airline."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airline = Airline.query.get_or_404(airline_id)
    form = AirlineForm()
    
    if form.validate_on_submit():
        airline.name = form.name.data
        airline.code = form.code.data.upper()
        airline.logo_url = form.logo_url.data
        
        db.session.commit()
        
        flash('Airline has been updated!', 'success')
        return redirect(url_for('admin.airlines'))
    
    elif request.method == 'GET':
        form.name.data = airline.name
        form.code.data = airline.code
        form.logo_url.data = airline.logo_url
    
    return render_template('admin/edit_airline.html', form=form, airline=airline)

@admin_bp.route('/airlines/delete/<int:airline_id>', methods=['POST'])
@login_required
def delete_airline(airline_id):
    """Delete airline."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airline = Airline.query.get_or_404(airline_id)
    
    # Check if the airline has any flights
    if airline.flights:
        flash('Cannot delete airline. There are flights associated with it.', 'danger')
        return redirect(url_for('admin.airlines'))
    
    db.session.delete(airline)
    db.session.commit()
    
    flash('Airline has been deleted!', 'success')
    return redirect(url_for('admin.airlines'))

@admin_bp.route('/flights/add', methods=['GET', 'POST'])
@login_required
def add_flight():
    """Add new flight."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = FlightForm()
    
    if form.validate_on_submit():
        # Convert string datetime to Python datetime
        departure_time = datetime.strptime(form.departure_time.data, '%Y-%m-%dT%H:%M')
        arrival_time = datetime.strptime(form.arrival_time.data, '%Y-%m-%dT%H:%M')
        
        flight = Flight(
            flight_number=form.flight_number.data,
            departure_airport_id=form.departure_airport_id.data,
            arrival_airport_id=form.arrival_airport_id.data,
            airline_id=form.airline_id.data,
            departure_time=departure_time,
            arrival_time=arrival_time,
            base_price=form.base_price.data,
            total_seats=form.total_seats.data,
            aircraft_type=form.aircraft_type.data
        )
        
        db.session.add(flight)
        db.session.commit()
        
        flash('Flight has been added!', 'success')
        return redirect(url_for('admin.flights'))
    
    return render_template('admin/add_flight.html', form=form)

@admin_bp.route('/flights/edit/<int:flight_id>', methods=['GET', 'POST'])
@login_required
def edit_flight(flight_id):
    """Edit flight."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight = Flight.query.get_or_404(flight_id)
    form = FlightForm()
    
    if form.validate_on_submit():
        # Convert string datetime to Python datetime
        departure_time = datetime.strptime(form.departure_time.data, '%Y-%m-%dT%H:%M')
        arrival_time = datetime.strptime(form.arrival_time.data, '%Y-%m-%dT%H:%M')
        
        flight.flight_number = form.flight_number.data
        flight.departure_airport_id = form.departure_airport_id.data
        flight.arrival_airport_id = form.arrival_airport_id.data
        flight.airline_id = form.airline_id.data
        flight.departure_time = departure_time
        flight.arrival_time = arrival_time
        flight.base_price = form.base_price.data
        flight.total_seats = form.total_seats.data
        flight.aircraft_type = form.aircraft_type.data
        
        db.session.commit()
        flash('Flight has been updated!', 'success')
        return redirect(url_for('admin.flights'))
    
    # Pre-populate form with flight data
    elif request.method == 'GET':
        form.flight_number.data = flight.flight_number
        form.departure_airport_id.data = flight.departure_airport_id
        form.arrival_airport_id.data = flight.arrival_airport_id
        form.airline_id.data = flight.airline_id if flight.airline_id else None
        form.departure_time.data = flight.departure_time.strftime('%Y-%m-%dT%H:%M')
        form.arrival_time.data = flight.arrival_time.strftime('%Y-%m-%dT%H:%M')
        form.base_price.data = flight.base_price
        form.total_seats.data = flight.total_seats
        form.aircraft_type.data = flight.aircraft_type
    
    # Pass the query objects needed for the template
    return render_template('admin/edit_flight.html', form=form, flight=flight, 
                          booking_query=Booking.query, 
                          user_query=User.query,
                          fare_class_query=FareClass.query)

@admin_bp.route('/flights/delete/<int:flight_id>', methods=['POST'])
@login_required
def delete_flight(flight_id):
    """Delete flight."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight = Flight.query.get_or_404(flight_id)
    
    # Delete associated flight fares
    FlightFare.query.filter_by(flight_id=flight.id).delete()
    
    # Delete associated bookings
    Booking.query.filter_by(flight_id=flight.id).delete()
    
    # Delete flight
    db.session.delete(flight)
    db.session.commit()
    
    flash('Flight has been deleted!', 'success')
    return redirect(url_for('admin.flights'))

@admin_bp.route('/flights/fares/<int:flight_id>')
@login_required
def flight_fares(flight_id):
    """Flight fares management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight = Flight.query.get_or_404(flight_id)
    fares = FlightFare.query.filter_by(flight_id=flight_id).all()
    booking_query = Booking.query
    
    return render_template('admin/flight_fares.html', 
                          flight=flight, 
                          fares=fares, 
                          booking_query=booking_query)

@admin_bp.route('/flights/fares/add/<int:flight_id>', methods=['GET', 'POST'])
@login_required
def add_flight_fare(flight_id):
    """Add flight fare."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight = Flight.query.get_or_404(flight_id)
    form = FlightFareForm()
    
    # Set flight ID
    form.flight_id.data = flight_id
    
    if form.validate_on_submit():
        # Check if fare class already exists for this flight
        existing = FlightFare.query.filter_by(
            flight_id=flight_id,
            fare_class_id=form.fare_class_id.data
        ).first()
        
        if existing:
            flash('This fare class already exists for this flight.', 'danger')
            return redirect(url_for('admin.flight_fares', flight_id=flight_id))
        
        # Check if seats allocation exceeds total seats
        total_allocated = db.session.query(db.func.sum(FlightFare.seats_allocated)) \
                         .filter(FlightFare.flight_id == flight_id).scalar() or 0
                         
        if total_allocated + form.seats_allocated.data > flight.total_seats:
            flash(f'Total seats allocation cannot exceed {flight.total_seats}.', 'danger')
            return redirect(url_for('admin.flight_fares', flight_id=flight_id))
        
        flight_fare = FlightFare(
            flight_id=flight_id,
            fare_class_id=form.fare_class_id.data,
            price=form.price.data,
            seats_allocated=form.seats_allocated.data
        )
        
        db.session.add(flight_fare)
        db.session.commit()
        
        flash('Flight fare has been added!', 'success')
        return redirect(url_for('admin.flight_fares', flight_id=flight_id))
    
    # Pass booking query for template
    booking_query = Booking.query
    
    return render_template('admin/add_flight_fare.html', form=form, flight=flight, booking_query=booking_query)

@admin_bp.route('/flights/fares/edit/<int:fare_id>', methods=['GET', 'POST'])
@login_required
def edit_flight_fare(fare_id):
    """Edit flight fare."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight_fare = FlightFare.query.get_or_404(fare_id)
    flight = Flight.query.get(flight_fare.flight_id)
    form = FlightFareForm()
    
    if form.validate_on_submit():
        # Check if seats allocation exceeds total seats
        total_allocated = db.session.query(db.func.sum(FlightFare.seats_allocated)) \
                         .filter(FlightFare.flight_id == flight_fare.flight_id, 
                                 FlightFare.id != fare_id).scalar() or 0
                         
        if total_allocated + form.seats_allocated.data > flight.total_seats:
            flash(f'Total seats allocation cannot exceed {flight.total_seats}.', 'danger')
            return redirect(url_for('admin.flight_fares', flight_id=flight_fare.flight_id))
        
        flight_fare.fare_class_id = form.fare_class_id.data
        flight_fare.price = form.price.data
        flight_fare.seats_allocated = form.seats_allocated.data
        
        db.session.commit()
        flash('Flight fare has been updated!', 'success')
        return redirect(url_for('admin.flight_fares', flight_id=flight_fare.flight_id))
    
    # Pre-populate form with fare data
    elif request.method == 'GET':
        form.flight_id.data = flight_fare.flight_id
        form.fare_class_id.data = flight_fare.fare_class_id
        form.price.data = flight_fare.price
        form.seats_allocated.data = flight_fare.seats_allocated
    
    # Pass booking query for template
    booking_query = Booking.query
    
    return render_template('admin/edit_flight_fare.html', form=form, flight_fare=flight_fare, flight=flight, booking_query=booking_query)

@admin_bp.route('/flights/fares/delete/<int:fare_id>', methods=['POST'])
@login_required
def delete_flight_fare(fare_id):
    """Delete flight fare."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    flight_fare = FlightFare.query.get_or_404(fare_id)
    flight_id = flight_fare.flight_id
    
    # Check if there are bookings with this fare class
    bookings = Booking.query.filter_by(
        flight_id=flight_id,
        fare_class_id=flight_fare.fare_class_id
    ).first()
    
    if bookings:
        flash('Cannot delete fare class with existing bookings.', 'danger')
        return redirect(url_for('admin.flight_fares', flight_id=flight_id))
    
    # Delete flight fare
    db.session.delete(flight_fare)
    db.session.commit()
    
    flash('Flight fare has been deleted!', 'success')
    return redirect(url_for('admin.flight_fares', flight_id=flight_id))

@admin_bp.route('/fare-classes')
@login_required
def fare_classes():
    """Fare classes management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    fare_classes = FareClass.query.all()
    return render_template('admin/fare_classes.html', fare_classes=fare_classes)

@admin_bp.route('/fare-classes/add', methods=['GET', 'POST'])
@login_required
def add_fare_class():
    """Add new fare class."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = FareClassForm()
    
    if form.validate_on_submit():
        fare_class = FareClass(
            name=form.name.data,
            description=form.description.data,
            price_multiplier=form.price_multiplier.data
        )
        
        db.session.add(fare_class)
        db.session.commit()
        
        flash('Fare class has been added!', 'success')
        return redirect(url_for('admin.fare_classes'))
    
    return render_template('admin/add_fare_class.html', form=form)

@admin_bp.route('/fare-classes/edit/<int:fare_class_id>', methods=['GET', 'POST'])
@login_required
def edit_fare_class(fare_class_id):
    """Edit fare class."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    fare_class = FareClass.query.get_or_404(fare_class_id)
    form = FareClassForm()
    
    if form.validate_on_submit():
        fare_class.name = form.name.data
        fare_class.description = form.description.data
        fare_class.price_multiplier = form.price_multiplier.data
        
        db.session.commit()
        flash('Fare class has been updated!', 'success')
        return redirect(url_for('admin.fare_classes'))
    
    # Pre-populate form with fare class data
    elif request.method == 'GET':
        form.name.data = fare_class.name
        form.description.data = fare_class.description
        form.price_multiplier.data = fare_class.price_multiplier
    
    return render_template('admin/edit_fare_class.html', form=form, fare_class=fare_class)

@admin_bp.route('/fare-classes/delete/<int:fare_class_id>', methods=['POST'])
@login_required
def delete_fare_class(fare_class_id):
    """Delete fare class."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    fare_class = FareClass.query.get_or_404(fare_class_id)
    
    # Check if there are flight fares using this fare class
    flight_fares = FlightFare.query.filter_by(fare_class_id=fare_class.id).first()
    
    if flight_fares:
        flash('Cannot delete fare class that is in use.', 'danger')
        return redirect(url_for('admin.fare_classes'))
    
    # Delete fare class
    db.session.delete(fare_class)
    db.session.commit()
    
    flash('Fare class has been deleted!', 'success')
    return redirect(url_for('admin.fare_classes'))

@admin_bp.route('/airports')
@login_required
def airports():
    """Airports management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airports = Airport.query.all()
    return render_template('admin/airports.html', airports=airports)

@admin_bp.route('/airports/add', methods=['GET', 'POST'])
@login_required
def add_airport():
    """Add new airport."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = AirportForm()
    
    if form.validate_on_submit():
        # Check if airport code already exists
        existing = Airport.query.filter_by(code=form.code.data.upper()).first()
        
        if existing:
            flash('Airport code already exists.', 'danger')
            return render_template('admin/add_airport.html', form=form)
        
        airport = Airport(
            code=form.code.data.upper(),
            name=form.name.data,
            city=form.city.data,
            country=form.country.data
        )
        
        db.session.add(airport)
        db.session.commit()
        
        flash('Airport has been added!', 'success')
        return redirect(url_for('admin.airports'))
    
    return render_template('admin/add_airport.html', form=form)

@admin_bp.route('/airports/edit/<int:airport_id>', methods=['GET', 'POST'])
@login_required
def edit_airport(airport_id):
    """Edit airport."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airport = Airport.query.get_or_404(airport_id)
    form = AirportForm()
    
    if form.validate_on_submit():
        # Check if airport code already exists (if changed)
        if form.code.data.upper() != airport.code:
            existing = Airport.query.filter_by(code=form.code.data.upper()).first()
            
            if existing:
                flash('Airport code already exists.', 'danger')
                return render_template('admin/edit_airport.html', form=form, airport=airport)
        
        airport.code = form.code.data.upper()
        airport.name = form.name.data
        airport.city = form.city.data
        airport.country = form.country.data
        
        db.session.commit()
        flash('Airport has been updated!', 'success')
        return redirect(url_for('admin.airports'))
    
    # Pre-populate form with airport data
    elif request.method == 'GET':
        form.code.data = airport.code
        form.name.data = airport.name
        form.city.data = airport.city
        form.country.data = airport.country
    
    return render_template('admin/edit_airport.html', form=form, airport=airport)

@admin_bp.route('/airports/delete/<int:airport_id>', methods=['POST'])
@login_required
def delete_airport(airport_id):
    """Delete airport."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    airport = Airport.query.get_or_404(airport_id)
    
    # Check if there are flights using this airport
    flights = Flight.query.filter(
        or_(
            Flight.departure_airport_id == airport.id,
            Flight.arrival_airport_id == airport.id
        )
    ).first()
    
    if flights:
        flash('Cannot delete airport that is in use.', 'danger')
        return redirect(url_for('admin.airports'))
    
    # Delete airport
    db.session.delete(airport)
    db.session.commit()
    
    flash('Airport has been deleted!', 'success')
    return redirect(url_for('admin.airports'))

@admin_bp.route('/bookings')
@login_required
def bookings():
    """Bookings management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    bookings = Booking.query.all()
    
    # Get details for each booking
    booking_details = []
    for booking in bookings:
        user = User.query.get(booking.user_id)
        flight = Flight.query.get(booking.flight_id)
        fare_class = FareClass.query.get(booking.fare_class_id)
        
        booking_details.append({
            'booking': booking,
            'user': user,
            'flight': flight,
            'fare_class': fare_class
        })
    
    return render_template('admin/bookings.html', booking_details=booking_details)

@admin_bp.route('/promotions')
@login_required
def promotions():
    """Promotions management page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    promotions = Promotion.query.all()
    return render_template('admin/promotions.html', promotions=promotions)

@admin_bp.route('/promotions/add', methods=['GET', 'POST'])
@login_required
def add_promotion():
    """Add new promotion."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    form = PromotionForm()
    
    if form.validate_on_submit():
        # Check if promotion code already exists
        existing = Promotion.query.filter_by(code=form.code.data.upper()).first()
        
        if existing:
            flash('Promotion code already exists.', 'danger')
            return render_template('admin/add_promotion.html', form=form)
        
        # Convert string dates to datetime
        valid_from = datetime.strptime(form.valid_from.data, '%Y-%m-%d')
        valid_to = datetime.strptime(form.valid_to.data, '%Y-%m-%d')
        
        promotion = Promotion(
            code=form.code.data.upper(),
            discount_percent=form.discount_percent.data,
            valid_from=valid_from,
            valid_to=valid_to,
            max_uses=form.max_uses.data,
            is_active=form.is_active.data
        )
        
        db.session.add(promotion)
        db.session.commit()
        
        flash('Promotion has been added!', 'success')
        return redirect(url_for('admin.promotions'))
    
    return render_template('admin/add_promotion.html', form=form)

@admin_bp.route('/promotions/edit/<int:promotion_id>', methods=['GET', 'POST'])
@login_required
def edit_promotion(promotion_id):
    """Edit promotion."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    promotion = Promotion.query.get_or_404(promotion_id)
    form = PromotionForm()
    
    if form.validate_on_submit():
        # Check if promotion code already exists (if changed)
        if form.code.data.upper() != promotion.code:
            existing = Promotion.query.filter_by(code=form.code.data.upper()).first()
            
            if existing:
                flash('Promotion code already exists.', 'danger')
                return render_template('admin/edit_promotion.html', form=form, promotion=promotion)
        
        # Convert string dates to datetime
        valid_from = datetime.strptime(form.valid_from.data, '%Y-%m-%d')
        valid_to = datetime.strptime(form.valid_to.data, '%Y-%m-%d')
        
        promotion.code = form.code.data.upper()
        promotion.discount_percent = form.discount_percent.data
        promotion.valid_from = valid_from
        promotion.valid_to = valid_to
        promotion.max_uses = form.max_uses.data
        promotion.is_active = form.is_active.data
        
        db.session.commit()
        flash('Promotion has been updated!', 'success')
        return redirect(url_for('admin.promotions'))
    
    # Pre-populate form with promotion data
    elif request.method == 'GET':
        form.code.data = promotion.code
        form.discount_percent.data = promotion.discount_percent
        form.valid_from.data = promotion.valid_from.strftime('%Y-%m-%d')
        form.valid_to.data = promotion.valid_to.strftime('%Y-%m-%d')
        form.max_uses.data = promotion.max_uses
        form.is_active.data = promotion.is_active
    
    return render_template('admin/edit_promotion.html', form=form, promotion=promotion)

@admin_bp.route('/promotions/delete/<int:promotion_id>', methods=['POST'])
@login_required
def delete_promotion(promotion_id):
    """Delete promotion."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    promotion = Promotion.query.get_or_404(promotion_id)
    
    # Delete promotion
    db.session.delete(promotion)
    db.session.commit()
    
    flash('Promotion has been deleted!', 'success')
    return redirect(url_for('admin.promotions'))

@admin_bp.route('/analytics')
@login_required
def analytics():
    """Analytics page."""
    if not current_user.is_admin:
        flash('You do not have permission to access the admin panel.', 'danger')
        return redirect(url_for('main.index'))
    
    # Get analytics data
    analytics = get_analytics_data()
    
    # Additional statistics
    # Bookings by fare class
    bookings_by_class = db.session.query(
        FareClass.name, 
        db.func.count(Booking.id)
    ).join(
        Booking, Booking.fare_class_id == FareClass.id
    ).filter(
        Booking.status == 'confirmed'
    ).group_by(
        FareClass.name
    ).all()
    
    # Airports with most departures
    top_departure_airports = db.session.query(
        Airport.code,
        Airport.city,
        db.func.count(Flight.id).label('flight_count')
    ).join(
        Flight, Flight.departure_airport_id == Airport.id
    ).group_by(
        Airport.code,
        Airport.city
    ).order_by(
        db.func.count(Flight.id).desc()
    ).limit(5).all()
    
    # Airports with most arrivals
    top_arrival_airports = db.session.query(
        Airport.code,
        Airport.city,
        db.func.count(Flight.id).label('flight_count')
    ).join(
        Flight, Flight.arrival_airport_id == Airport.id
    ).group_by(
        Airport.code,
        Airport.city
    ).order_by(
        db.func.count(Flight.id).desc()
    ).limit(5).all()
    
    return render_template(
        'admin/analytics.html',
        analytics=analytics,
        bookings_by_class=bookings_by_class,
        top_departure_airports=top_departure_airports,
        top_arrival_airports=top_arrival_airports,
        airport_query=Airport.query,
        user_query=User.query,
        flight_query=Flight.query,
        fare_class_query=FareClass.query
    )

# API Routes for AJAX calls
@main_bp.route('/api/flights/<int:flight_id>/seats')
def api_flight_seats(flight_id):
    """API endpoint to get flight seats."""
    flight = Flight.query.get_or_404(flight_id)
    fare_class_id = request.args.get('fare_class_id', type=int)
    
    if not fare_class_id:
        return jsonify({'error': 'Fare class ID is required'}), 400
    
    # Get booked seats
    booked_seats = Booking.query.filter_by(
        flight_id=flight_id, 
        fare_class_id=fare_class_id,
        status='confirmed'
    ).with_entities(Booking.seat_number).all()
    
    booked_seats = [seat[0] for seat in booked_seats if seat[0]]
    
    # Get total seats for this fare class
    flight_fare = FlightFare.query.filter_by(
        flight_id=flight_id,
        fare_class_id=fare_class_id
    ).first()
    
    if not flight_fare:
        return jsonify({'error': 'Fare class not available for this flight'}), 400
    
    return jsonify({
        'total_seats': flight_fare.seats_allocated,
        'booked_seats': booked_seats
    })

@main_bp.route('/api/promotions/validate')
def api_validate_promotion():
    """API endpoint to validate promotion code."""
    code = request.args.get('code')
    
    if not code:
        return jsonify({'valid': False, 'message': 'No promotion code provided.'}), 400
    
    promotion = Promotion.query.filter_by(code=code.upper()).first()
    
    if not promotion:
        return jsonify({'valid': False, 'message': 'Invalid promotion code.'}), 404
    
    if not promotion.is_valid():
        if promotion.current_uses >= promotion.max_uses:
            return jsonify({'valid': False, 'message': 'Promotion code has reached its usage limit.'}), 400
        elif promotion.valid_from > datetime.datetime.now():
            return jsonify({'valid': False, 'message': 'Promotion code is not yet active.'}), 400
        elif promotion.valid_to < datetime.datetime.now():
            return jsonify({'valid': False, 'message': 'Promotion code has expired.'}), 400
        else:
            return jsonify({'valid': False, 'message': 'Promotion code is not active.'}), 400
    
    return jsonify({
        'valid': True,
        'discount_percent': promotion.discount_percent,
        'message': f'Promotion code valid for {promotion.discount_percent}% discount!'
    })
