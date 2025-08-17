from flask_sqlalchemy import SQLAlchemy
from flask import Flask

db = SQLAlchemy()

def init_db(app: Flask):
    """Initializes the database with the Flask app."""
    app.config.from_object('config.Config') # Load database URI from config
    db.init_app(app)
    with app.app_context():
        db.create_all() # Create all tables defined in models if they don't exist
    print("Database initialized and tables created (if not existing).")

def get_db():
    """Returns the SQLAlchemy database instance."""
    return db
    