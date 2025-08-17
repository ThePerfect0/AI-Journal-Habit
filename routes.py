from flask import Blueprint, request, jsonify
from functools import wraps
import jwt
from controllers import (
    register_user, login_user,
    save_journal_entry, get_journal_entries, delete_journal_entry,
    add_or_update_habit, update_habit_status, get_user_habits
)

from config import Config

# Create a Blueprint for API routes
api_bp = Blueprint('api', __name__, url_prefix='/api')

# --- JWT Authentication Decorator ---
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization', None)
        if not auth_header or len(auth_header.split()) != 2:
            return jsonify({"message": "Token is missing or invalid!"}), 401

        token = auth_header.split()[1]

        try:
            data = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"])
            request.user_id = data['user_id']
        except jwt.ExpiredSignatureError:
            return jsonify({"message": "Token has expired!"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"message": "Token is invalid!"}), 401
        except Exception as e:
            return jsonify({"message": f"Token error: {str(e)}"}), 401

        return f(*args, **kwargs)
    return decorated

# --- User Authentication Routes ---

@api_bp.route('/register', methods=['POST'])
def register():
    """Endpoint for user registration."""
    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')

    if not all([name, email, password]):
        return jsonify({"error": "Missing required fields (name, email, password)"}), 400

    response, status_code = register_user(name, email, password)
    return jsonify(response), status_code

@api_bp.route('/login', methods=['POST'])
def login():
    """Endpoint for user login."""
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    if not all([email, password]):
        return jsonify({"error": "Missing required fields (email, password)"}), 400

    response, status_code = login_user(email, password)
    return jsonify(response), status_code

# --- Journal Entry Routes ---

@api_bp.route('/journal', methods=['POST'])
@token_required
def create_journal():
    """Endpoint to save a new journal entry."""
    data = request.get_json()
    text = data.get('text')
    entry_date = data.get('date') # Optional: date can be passed for specific entries

    if not text:
        return jsonify({"error": "Journal text cannot be empty"}), 400

    response, status_code = save_journal_entry(request.user_id, text, entry_date)
    return jsonify(response), status_code

@api_bp.route('/journal', methods=['GET'])
@token_required
def get_journals():
    """Endpoint to retrieve journal entries."""
    # Query parameters for date filtering
    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')

    response, status_code = get_journal_entries(request.user_id, start_date, end_date)
    return jsonify(response), status_code

# --- Habit Routes ---

@api_bp.route('/habits', methods=['POST'])
@token_required
def create_habit():
    """Endpoint to add a new habit."""
    data = request.get_json()
    habit_name = data.get('habit_name')

    if not habit_name:
        return jsonify({"error": "Habit name cannot be empty"}), 400

    response, status_code = add_or_update_habit(request.user_id, habit_name)
    return jsonify(response), status_code

@api_bp.route('/habits/<int:habit_id>', methods=['PUT'])
@token_required
def update_habit(habit_id):
    """Endpoint to update a habit's status (mark complete/incomplete)."""
    data = request.get_json()
    completed = data.get('completed', True) # Default to true for marking as complete

    response, status_code = update_habit_status(request.user_id, habit_id, completed)
    return jsonify(response), status_code

@api_bp.route('/habits', methods=['GET'])
@token_required
def get_habits():
    """Endpoint to retrieve all habits for the authenticated user."""
    response, status_code = get_user_habits(request.user_id)
    return jsonify(response), status_code

@api_bp.route('/journal/<int:entry_id>', methods=['DELETE'])
@token_required
def delete_journal(entry_id):
    """Endpoint to delete a journal entry."""
    response, status_code = delete_journal_entry(request.user_id, entry_id)
    return jsonify(response), status_code
    