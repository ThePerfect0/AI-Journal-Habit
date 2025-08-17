import os
from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from database import init_db, db  # Import db here for error handler
from routes import api_bp

def create_app():
    """Creates and configures the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize CORS - restrict origins in production
    if os.environ.get("FLASK_ENV") == "production":
        CORS(app, resources={r"/api/*": {"origins": "https://yourfrontend.com"}})
    else:
        CORS(app)  # Allow all origins in development
    
    # Initialize database
    init_db(app)

    # Register blueprints (routes)
    app.register_blueprint(api_bp)

    # Basic route for testing
    @app.route('/')
    def index():
        return jsonify({"message": "AI Habit & Journal Assistant API is running!"})

    # Error handling
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Not found", "message": "The requested URL was not found on the server."}), 404

    @app.errorhandler(500)
    def internal_error(error):
        try:
            db.session.rollback()  # Safely rollback if db is initialized
        except Exception:
            pass
        return jsonify({"error": "Internal server error", "message": "Something went wrong on the server."}), 500

    return app

if __name__ == '__main__':
    app = create_app()
    # For deployment: get port from environment, default to 5000
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get("FLASK_ENV") != "production"
    app.run(host='0.0.0.0', port=port, debug=debug_mode)
    