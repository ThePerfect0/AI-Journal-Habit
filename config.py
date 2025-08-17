import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Base configuration class."""
    SECRET_KEY = os.getenv('SECRET_KEY', 'default_secret_key_for_dev') # Replace with strong key in .env
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///site.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False # Suppress SQLAlchemy warning
    JWT_SECRET_KEY = os.getenv('SECRET_KEY', 'default_jwt_secret_key') # Reusing SECRET_KEY for JWT
    GOOGLE_STUDIO_API_KEY = os.getenv('GOOGLE_STUDIO_API_KEY')
    # Add other configuration variables here if needed
    # e.g., OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')