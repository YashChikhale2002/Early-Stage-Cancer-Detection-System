from flask import Flask
from app.extensions import db, login_manager, migrate
from app.config import Config
import os

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Ensure instance and upload folders exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.instance_path), exist_ok=True)
    
    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    
    # Register blueprints
    from app.auth.routes import auth_bp
    from app.admin.routes import admin_bp
    from app.user.routes import user_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(user_bp, url_prefix='/user')
    
    # Register main routes
    from app import routes
    app.register_blueprint(routes.main_bp)
    
    # Create database tables
    with app.app_context():
        db.create_all()
        # Create default admin user
        from app.models import User
        admin = User.query.filter_by(email='admin@cancer.com').first()
        if not admin:
            admin_user = User(
                username='admin',
                email='admin@cancer.com',
                is_admin=True
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            print("Default admin created: admin@cancer.com / admin123")
    
    return app
