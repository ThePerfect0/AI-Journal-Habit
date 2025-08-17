from datetime import datetime, date, timedelta, timezone
import jwt
import requests
import json
from passlib.hash import pbkdf2_sha256
from sqlalchemy.exc import IntegrityError
from database import db
from models import User, JournalEntry, Habit
from config import Config

# --- Authentication Controllers ---

def register_user(name, email, password):
    """Registers a new user after hashing the password."""
    hashed_password = pbkdf2_sha256.hash(password)
    new_user = User(name=name, email=email, password_hash=hashed_password)
    try:
        db.session.add(new_user)
        db.session.commit()
        return {"message": "User registered successfully"}, 201
    except IntegrityError:
        db.session.rollback()
        return {"error": "Email already registered"}, 409
    except Exception as e:
        db.session.rollback()
        return {"error": str(e)}, 500

def login_user(email, password):
    """Authenticates a user and generates a JWT token."""
    user = User.query.filter_by(email=email).first()
    if not user or not pbkdf2_sha256.verify(password, user.password_hash):
        return {"error": "Invalid email or password"}, 401

    # Generate JWT token
    token_payload = {
        'user_id': user.id,
        'email': user.email,
        'exp': datetime.now(timezone.utc) + timedelta(days=1) # Token valid for 1 day
    }
    token = jwt.encode(token_payload, Config.JWT_SECRET_KEY, algorithm='HS256')
    return {"message": "Login successful", "token": token, "user": {"id": user.id, "name": user.name, "email": user.email}}, 200

# --- Journal Controllers ---

def save_journal_entry(user_id, text, entry_date_str=None):
    """Saves a journal entry and triggers AI analysis - ALWAYS creates new entry."""
    entry_date = datetime.strptime(entry_date_str, '%Y-%m-%d').date() if entry_date_str else date.today()

    # ALWAYS create new entry instead of updating existing
    new_entry = JournalEntry(user_id=user_id, text=text, entry_date=entry_date)
    db.session.add(new_entry)
    print(f"Creating new journal entry for user {user_id} on {entry_date}")

    # Call AI for insights
    ai_mood, ai_summary = analyze_journal_entry_with_ai(text)
    new_entry.mood = ai_mood
    new_entry.ai_insights = ai_summary

    try:
        db.session.commit()
        return {"message": "Journal entry saved and analyzed successfully", "entry_id": new_entry.id, "mood": new_entry.mood, "ai_insights": new_entry.ai_insights}, 200
    except Exception as e:
        db.session.rollback()
        return {"error": f"Failed to save journal entry: {str(e)}"}, 500

def delete_journal_entry(user_id, entry_id):
    """Deletes a journal entry for the authenticated user."""
    entry = JournalEntry.query.filter_by(user_id=user_id, id=entry_id).first()
    if not entry:
        return {"error": "Journal entry not found"}, 404
    
    try:
        db.session.delete(entry)
        db.session.commit()
        return {"message": "Journal entry deleted successfully"}, 200
    except Exception as e:
        db.session.rollback()
        return {"error": f"Failed to delete journal entry: {str(e)}"}, 500

def get_journal_entries(user_id, start_date_str=None, end_date_str=None):
    """Retrieves journal entries for a user, optionally filtered by date range."""
    query = JournalEntry.query.filter_by(user_id=user_id).order_by(JournalEntry.entry_date.desc())

    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        query = query.filter(JournalEntry.entry_date >= start_date)
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        query = query.filter(JournalEntry.entry_date <= end_date)

    entries = query.all()
    # Format dates for JSON serialization
    formatted_entries = [{
        "id": entry.id,
        "date": entry.entry_date.strftime('%Y-%m-%d'),
        "text": entry.text,
        "mood": entry.mood,
        "ai_insights": entry.ai_insights,
        "created_at": entry.created_at.isoformat()
    } for entry in entries]
    return {"journal_entries": formatted_entries}, 200

# --- Habit Controllers ---

def add_or_update_habit(user_id, habit_name):
    """Adds a new habit or returns an existing one."""
    habit = Habit.query.filter_by(user_id=user_id, habit_name=habit_name).first()
    if habit:
        return {"message": "Habit already exists", "habit_id": habit.id}, 200
    else:
        new_habit = Habit(user_id=user_id, habit_name=habit_name)
        db.session.add(new_habit)
        try:
            db.session.commit()
            return {"message": "Habit added successfully", "habit_id": new_habit.id}, 201
        except Exception as e:
            db.session.rollback()
            return {"error": f"Failed to add habit: {str(e)}"}, 500

def update_habit_status(user_id, habit_id, completed=True):
    """Updates the completion status and streak for a habit."""
    habit = Habit.query.filter_by(user_id=user_id, id=habit_id).first()
    if not habit:
        return {"error": "Habit not found"}, 404

    today = date.today()
    completed_dates = habit.get_completed_dates()

    # Check if already marked for today
    if today in completed_dates and completed:
        return {"message": "Habit already marked as complete for today", "habit": format_habit_for_response(habit)}, 200

    if completed:
        habit.add_completed_date(today)
        # Calculate new streak
        current_streak = 0
        expected_date = today
        # Iterate backwards from today to calculate streak
        for i in range(len(completed_dates) -1, -1, -1):
            if completed_dates[i] == expected_date:
                current_streak += 1
                expected_date -= timedelta(days=1)
            elif completed_dates[i] < expected_date - timedelta(days=1): # Gap in streak
                break
        habit.streak_count = current_streak
    else: # Unmark habit for today (optional, but good for corrections)
        if today in completed_dates:
            habit.completed_dates_str = ','.join([d.strftime('%Y-%m-%d') for d in completed_dates if d != today])
            # Recalculate streak after unmarking
            habit.streak_count = calculate_streak(habit.get_completed_dates(), today - timedelta(days=1)) # Recalculate based on previous day
        else:
            return {"message": "Habit not marked as complete for today"}, 200

    try:
        db.session.commit()
        return {"message": "Habit status updated", "habit": format_habit_for_response(habit)}, 200
    except Exception as e:
        db.session.rollback()
        return {"error": f"Failed to update habit status: {str(e)}"}, 500

def calculate_streak(completed_dates, current_date):
    """Helper to calculate streak for a given set of completed dates up to current_date."""
    if not completed_dates:
        return 0

    sorted_dates = sorted(completed_dates, reverse=True) # Sort in descending order
    streak = 0
    expected_date = current_date

    for d in sorted_dates:
        if d == expected_date:
            streak += 1
            expected_date -= timedelta(days=1)
        elif d < expected_date: # A day was missed
            break
        # If d > expected_date, it means the completed date is in the future relative to our current_date logic, ignore for streak calculation
    return streak

def get_user_habits(user_id):
    """Retrieves all habits for a user, calculating today's status and streak."""
    habits = Habit.query.filter_by(user_id=user_id).all()
    today = date.today()
    formatted_habits = []
    for habit in habits:
        is_completed_today = today in habit.get_completed_dates()
        # Recalculate streak to ensure it's up-to-date with current date
        # The streak should represent consecutive days *up to yesterday* if today is not completed,
        # or *up to today* if today is completed.
        
        # We need to make sure the streak calculation considers the "today" mark correctly
        # If today is completed, streak includes today. If not, streak ends yesterday.
        current_streak = calculate_streak(habit.get_completed_dates(), today)
        if not is_completed_today: # If not completed today, streak ends yesterday
             current_streak = calculate_streak(habit.get_completed_dates(), today - timedelta(days=1))

        formatted_habits.append({
            "id": habit.id,
            "habit_name": habit.habit_name,
            "streak_count": current_streak, # This will be the actual, up-to-date streak
            "completed_today": is_completed_today,
            "last_completed_date": max(habit.get_completed_dates()).strftime('%Y-%m-%d') if habit.get_completed_dates() else None,
            "completed_dates": [d.strftime('%Y-%m-%d') for d in habit.get_completed_dates()], # For trend graphs
            "created_at": habit.created_at.isoformat()
        })
    return {"habits": formatted_habits}, 200

def format_habit_for_response(habit):
    """Helper function to format habit object for API response."""
    today = date.today()
    is_completed_today = today in habit.get_completed_dates()
    current_streak = calculate_streak(habit.get_completed_dates(), today)
    if not is_completed_today: # If not completed today, streak ends yesterday
        current_streak = calculate_streak(habit.get_completed_dates(), today - timedelta(days=1))

    return {
        "id": habit.id,
        "habit_name": habit.habit_name,
        "streak_count": current_streak,
        "completed_today": is_completed_today,
        "last_completed_date": max(habit.get_completed_dates()).strftime('%Y-%m-%d') if habit.get_completed_dates() else None,
        "completed_dates": [d.strftime('%Y-%m-%d') for d in habit.get_completed_dates()],
        "created_at": habit.created_at.isoformat()
    }

# --- AI Integration ---

def analyze_journal_entry_with_ai(journal_text):
    """
    Calls Google Gemini API to get insights from journal text.
    Returns detected mood and a summary.
    """
    api_key = Config.GOOGLE_STUDIO_API_KEY
    if not api_key:
        print("WARNING: GOOGLE_STUDIO_API_KEY is not set. AI analysis will return placeholders.")
        return "Neutral", "AI analysis unavailable. Please set GOOGLE_STUDIO_API_KEY in your .env file."

    google_ai_endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

    headers = {
        "Content-Type": "application/json",
        "X-goog-api-key": api_key,
    }
    
    prompt_text = f"""You are a personal AI assistant helping someone reflect on their journal entry. Analyze their writing and provide personalized feedback.

From their journal entry, identify:
1. Their primary mood (Happy, Sad, Anxious, Neutral, Grateful, Reflective, Stressed, etc.)
2. A brief, personal summary of their day/thoughts (2-3 sentences using "you" language)
3. One actionable, encouraging suggestion tailored specifically for them

Important: Use "you" language throughout - speak directly to the person as their personal AI coach.

Format your response as valid JSON:
{{
  "mood": "detected_mood",
  "summary": "Your personal summary using 'you' language",
  "suggestion": "Your personalized suggestion using 'you' language"
}}

Journal Entry: {journal_text}"""

    data = {
        "contents": [
            {
                "parts": [
                    {"text": prompt_text}
                ]
            }
        ]
    }

    try:
        response = requests.post(google_ai_endpoint, headers=headers, json=data, timeout=15)
        response.raise_for_status()
        ai_response = response.json()
        
        print("AI Raw Response:", ai_response)  # For debugging

        # SAFE parsing of AI response structure
        try:
            candidates = ai_response.get('candidates', [])
            if not candidates or not isinstance(candidates, list):
                return "Neutral", "AI response missing candidates or invalid format."
                
            first_candidate = candidates[0]
            if not isinstance(first_candidate, dict):
                return "Neutral", "AI candidate response invalid format."
                
            content = first_candidate.get('content', {})
            if not isinstance(content, dict):
                return "Neutral", "AI content missing or invalid format."
                
            parts = content.get('parts', [])
            if not parts or not isinstance(parts, list):
                return "Neutral", "AI parts missing or invalid format."
                
            raw_ai_text = parts[0].get('text', '').strip()
            
        except (KeyError, IndexError, TypeError) as e:
            print(f"Error extracting text from AI response: {e}")
            print("Full AI response structure:", ai_response)
            return "Neutral", f"AI response structure error: {str(e)}"
        
        if not raw_ai_text:
            return "Neutral", "AI returned empty response."
        
        # Clean up potential markdown formatting
        raw_ai_text = raw_ai_text.strip()
        
        # Handle markdown code blocks more carefully
        if raw_ai_text.startswith('```'):
            if raw_ai_text.endswith('```'):
                raw_ai_text = raw_ai_text[7:-3]  # Remove `````` from end
            else:
                raw_ai_text = raw_ai_text[7:]    # Just remove ```
        elif raw_ai_text.startswith('```'):
            if raw_ai_text.endswith('```'):
                raw_ai_text = raw_ai_text[3:-3]  # Remove ``` from both ends
            else:
                raw_ai_text = raw_ai_text[3:]    # Just remove ```
        
        raw_ai_text = raw_ai_text.strip()

        

        
        try:
            # Parse JSON response
            parsed_ai_data = json.loads(raw_ai_text)
            mood = parsed_ai_data.get("mood", "Neutral")
            summary = parsed_ai_data.get("summary", "No summary provided.")
            suggestion = parsed_ai_data.get("suggestion", "No suggestion provided.")
            full_insight = f"Summary: {summary}\n\nSuggestion: {suggestion}"
            return mood, full_insight
            
        except json.JSONDecodeError as e:
            print(f"JSON parsing error: {e}")
            print("AI response text:", raw_ai_text[:200])
            # Fallback: treat entire response as insight
            return "Neutral", f"AI Analysis: {raw_ai_text[:500]}..."

    except requests.exceptions.HTTPError as e:
        if hasattr(e, 'response') and e.response is not None:
            if e.response.status_code == 400:
                try:
                    error_detail = e.response.json().get('error', {}).get('message', 'Bad request')
                except:
                    error_detail = 'Bad request - unable to parse error details'
                print(f"API Error 400: {error_detail}")
                return "Neutral", f"API Error: {error_detail}"
            elif e.response.status_code == 403:
                print("API Error 403: Check your API key permissions")
                return "Neutral", "API Error: Invalid or unauthorized API key"
        print(f"HTTP Error: {e}")
        return "Neutral", f"API Error: {str(e)}"
        
    except requests.exceptions.RequestException as e:
        print(f"AI API call failed: {e}")
        return "Neutral", f"AI analysis failed: {str(e)}. Check API key and network."
        
    except Exception as e:
        print(f"Unexpected error during AI analysis: {e}")
        print("Full error details:", type(e).__name__)
        return "Neutral", f"Unexpected error during AI analysis: {str(e)}"
