import os
from flask import Flask
from config import Config
from extensions import db, jwt, mail, login_manager

def create_app(config_class=Config):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Initialize extensions with app
    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    login_manager.init_app(app)
    
    # Set login view
    login_manager.login_view = 'main.login'
    login_manager.login_message_category = 'info'
    
    # Import and register blueprints
    from routes import main_bp, admin_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # Create database tables if they don't exist
    with app.app_context():
        # Import models to ensure they're registered with SQLAlchemy
        import models
        db.create_all()
        
        # Create admin user if it doesn't exist
        from models import User
        from werkzeug.security import generate_password_hash
        
        admin_exists = User.query.filter_by(email='admin@skyflights.com').first()
        if not admin_exists:
            admin_user = User(
                name='Admin',
                email='admin@skyflights.com',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin_user)
            db.session.commit()
    
    return app

# Create app instance
app = create_app()

# User loader for flask-login
@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))
