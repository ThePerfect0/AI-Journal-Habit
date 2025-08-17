from datetime import datetime
from sqlalchemy.sql import func   # ✅ moved to the top (was incorrectly inside the class before)
from database import db
# No need for passlib here yet, it will be used in controllers for hashing/verification

class User(db.Model):
    """
    Represents a user in the system.
    Stores user authentication details.
    """
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False) # Increased length for modern hash algorithms like pbkdf2_sha256
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now())  # ✅ fixed

    # Relationships
    journal_entries = db.relationship('JournalEntry', backref='user', lazy=True, cascade="all, delete-orphan")
    habits = db.relationship('Habit', backref='user', lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f'<User {self.email}>'


class JournalEntry(db.Model):
    """
    Stores daily journal entries for users.
    Includes text, mood, and AI-generated insights.
    """
    __tablename__ = 'journal_entries'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    entry_date = db.Column(db.Date, nullable=False, server_default=func.current_date())  # ✅ fixed
    text = db.Column(db.Text, nullable=False)
    mood = db.Column(db.String(50), nullable=True) # e.g., 'Happy', 'Neutral', 'Sad'
    ai_insights = db.Column(db.Text, nullable=True) # AI-generated summary, suggestions
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now())  # ✅ fixed

    def __repr__(self):
        return f'<JournalEntry {self.entry_date} for User {self.user_id}>'


class Habit(db.Model):
    """
    Stores user habits, their streak count, and completion dates.
    """
    __tablename__ = 'habits'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    habit_name = db.Column(db.String(100), nullable=False)
    streak_count = db.Column(db.Integer, default=0, nullable=False)
    # Storing completed dates as a comma-separated string, or could use a separate table for more complex tracking
    # For simplicity, we'll store dates as strings 'YYYY-MM-DD'
    completed_dates_str = db.Column(db.Text, default="", nullable=False) # e.g., "2023-01-01,2023-01-02"
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now())  # ✅ fixed

    def get_completed_dates(self):
        """Converts the comma-separated string of dates to a list of date objects."""
        if not self.completed_dates_str:
            return []
        # Convert string dates to date objects for easier manipulation
        return [datetime.strptime(d, '%Y-%m-%d').date() for d in self.completed_dates_str.split(',') if d]

    def add_completed_date(self, date_obj):
        """Adds a date to the completed_dates string."""
        date_str = date_obj.strftime('%Y-%m-%d')
        dates = self.get_completed_dates()
        if date_obj not in dates: # Avoid duplicates
            dates.append(date_obj)
            # Sort to keep it clean and handle potential out-of-order additions
            dates.sort()
            self.completed_dates_str = ','.join([d.strftime('%Y-%m-%d') for d in dates])

    def __repr__(self):
        return f'<Habit {self.habit_name} for User {self.user_id}>'