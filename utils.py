import random
import string
import datetime
from dateutil.relativedelta import relativedelta
from flask import render_template
from flask_mail import Message
from extensions import mail, db
from models import Booking, Flight, FareClass, Promotion, Airline, Airport

def generate_booking_reference():
    """Generate a unique booking reference."""
    chars = string.ascii_uppercase + string.digits
    while True:
        reference = ''.join(random.choice(chars) for _ in range(6))
        exists = Booking.query.filter_by(booking_reference=reference).first()
        if not exists:
            return reference

def send_confirmation_email(user, booking):
    """Send booking confirmation email."""
    import os
    
    # Check if mail credentials are properly configured
    if not os.environ.get('MAIL_USERNAME') or not os.environ.get('MAIL_PASSWORD'):
        # In development, just log that email would be sent
        print(f"[DEV MODE] Would send confirmation email to {user.email} for booking {booking.booking_reference}")
        return
    
    try:
        flight = Flight.query.get(booking.flight_id)
        fare_class = FareClass.query.get(booking.fare_class_id)
        
        # Get current year for copyright in email footer
        current_year = datetime.datetime.utcnow().year
        
        subject = f"Booking Confirmation - {booking.booking_reference}"
        
        # Create email message
        msg = Message(
            subject=subject,
            recipients=[user.email],
        )
        
        msg.html = render_template(
            'emails/booking_confirmation.html',
            user=user,
            booking=booking,
            flight=flight,
            fare_class=fare_class,
            current_year=current_year
        )
        
        mail.send(msg)
    except Exception as e:
        # Log the error but don't crash the payment process
        print(f"Error sending confirmation email: {str(e)}")
        # In a production environment, you might want to log this to a proper logging system

def apply_promotion(total_price, promo_code):
    """Apply promotion code to total price."""
    if not promo_code:
        return total_price, None
    
    promotion = Promotion.query.filter_by(code=promo_code).first()
    
    if not promotion or not promotion.is_valid():
        return total_price, None
    
    # Calculate discount
    discount_amount = total_price * (promotion.discount_percent / 100)
    discounted_price = total_price - discount_amount
    
    # Increment usage count
    promotion.current_uses += 1
    db.session.commit()
    
    return discounted_price, promotion

def get_analytics_data():
    """Get data for analytics dashboard."""
    # Revenue calculation
    bookings = Booking.query.filter_by(status='confirmed', payment_status='paid').all()
    total_revenue = sum(Flight.query.get(b.flight_id).base_price * 
                        FareClass.query.get(b.fare_class_id).price_multiplier for b in bookings)
    
    # Bookings by month
    now = datetime.datetime.utcnow()
    months = [now - datetime.timedelta(days=30*i) for i in range(6)]
    bookings_by_month = []
    
    for month in months:
        start_of_month = datetime.datetime(month.year, month.month, 1)
        if month.month == 12:
            end_of_month = datetime.datetime(month.year + 1, 1, 1)
        else:
            end_of_month = datetime.datetime(month.year, month.month + 1, 1)
        
        count = Booking.query.filter(
            Booking.booking_date >= start_of_month,
            Booking.booking_date < end_of_month,
            Booking.status == 'confirmed'
        ).count()
        
        bookings_by_month.append({
            'month': start_of_month.strftime('%b %Y'),
            'count': count
        })
    
    # Popular routes
    from sqlalchemy import func
    
    popular_routes = db.session.query(
        Flight.departure_airport_id,
        Flight.arrival_airport_id,
        func.count(Booking.id).label('booking_count'),
        func.sum(Flight.base_price * FareClass.price_multiplier).label('revenue')
    ).join(
        Booking, Booking.flight_id == Flight.id
    ).join(
        FareClass, FareClass.id == Booking.fare_class_id
    ).filter(
        Booking.status == 'confirmed'
    ).group_by(
        Flight.departure_airport_id,
        Flight.arrival_airport_id
    ).order_by(
        func.count(Booking.id).desc()
    ).limit(5).all()
    
    # Top airlines by bookings
    top_airlines = db.session.query(
        Airline.id,
        Airline.name,
        Airline.logo_url,
        func.count(Flight.id).label('flight_count'),
        func.count(Booking.id).label('booking_count')
    ).join(
        Flight, Flight.airline_id == Airline.id
    ).join(
        Booking, Booking.flight_id == Flight.id
    ).filter(
        Booking.status == 'confirmed'
    ).group_by(
        Airline.id,
        Airline.name,
        Airline.logo_url
    ).order_by(
        func.count(Booking.id).desc()
    ).limit(5).all()
    
    # Booking status counts
    status_counts = {
        'confirmed': Booking.query.filter_by(status='confirmed').count(),
        'pending': Booking.query.filter_by(status='pending').count(),
        'cancelled': Booking.query.filter_by(status='cancelled').count()
    }
    
    # Fare class distribution
    fare_classes = FareClass.query.all()
    fare_class_names = [fc.name for fc in fare_classes]
    fare_class_counts = []
    
    for fc in fare_classes:
        count = Booking.query.filter_by(fare_class_id=fc.id, status='confirmed').count()
        fare_class_counts.append(count)
    
    # Monthly data for charts
    today = datetime.datetime.utcnow()
    months = []
    monthly_bookings = []
    monthly_revenue = []
    
    for i in range(6, -1, -1):
        # Get data for the past 6 months plus current month
        date = today.replace(day=1) - relativedelta(months=i)
        month_name = date.strftime('%b %Y')
        months.append(month_name)
        
        # Count bookings for this month
        start_date = date
        end_date = (date + relativedelta(months=1)) - relativedelta(days=1)
        
        bookings_count = Booking.query.filter(
            Booking.booking_date >= start_date,
            Booking.booking_date <= end_date,
            Booking.status == 'confirmed'
        ).count()
        
        monthly_bookings.append(bookings_count)
        
        # Calculate revenue for this month
        monthly_rev = db.session.query(
            func.sum(Flight.base_price * FareClass.price_multiplier)
        ).join(
            Booking, Booking.flight_id == Flight.id
        ).join(
            FareClass, FareClass.id == Booking.fare_class_id
        ).filter(
            Booking.booking_date >= start_date,
            Booking.booking_date <= end_date,
            Booking.status == 'confirmed'
        ).scalar() or 0
        
        monthly_revenue.append(float(monthly_rev))
    
    # Calculate trends
    if len(monthly_bookings) >= 2:
        current_month = monthly_bookings[-1]
        prev_month = monthly_bookings[-2]
        booking_trend = ((current_month - prev_month) / (prev_month if prev_month > 0 else 1)) * 100
    else:
        booking_trend = 0
        
    if len(monthly_revenue) >= 2:
        current_rev = monthly_revenue[-1]
        prev_rev = monthly_revenue[-2]
        revenue_trend = ((current_rev - prev_rev) / (prev_rev if prev_rev > 0 else 1)) * 100
    else:
        revenue_trend = 0
    
    # Calculate occupancy rate
    flights = Flight.query.all()
    total_capacity = 0
    total_bookings = 0
    
    for flight in flights:
        total_capacity += flight.total_seats
        bookings_count = Booking.query.filter_by(flight_id=flight.id, status='confirmed').count()
        total_bookings += bookings_count
    
    occupancy_rate = int((total_bookings / total_capacity) * 100) if total_capacity > 0 else 0
    
    # Average fare price
    avg_fare = db.session.query(
        func.avg(Flight.base_price * FareClass.price_multiplier)
    ).join(
        Booking, Booking.flight_id == Flight.id
    ).join(
        FareClass, FareClass.id == Booking.fare_class_id
    ).filter(
        Booking.status == 'confirmed'
    ).scalar() or 0
    
    return {
        'total_revenue': total_revenue,
        'total_bookings': db.session.query(Booking).filter_by(status='confirmed').count(),
        'bookings_by_month': bookings_by_month,
        'popular_routes': popular_routes,
        'top_airlines': top_airlines,
        'status_counts': status_counts,
        'fare_class_names': fare_class_names,
        'fare_class_counts': fare_class_counts,
        'months': months,
        'monthly_bookings': monthly_bookings,
        'monthly_revenue': monthly_revenue,
        'booking_trend': booking_trend,
        'revenue_trend': revenue_trend,
        'occupancy_rate': occupancy_rate,
        'avg_fare': avg_fare
    }
