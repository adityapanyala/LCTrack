import os
import uuid
import json
from flask import Flask, request, jsonify, redirect, session
from flask_cors import CORS
from dotenv import load_dotenv
import google.generativeai as genai
from notion_client import Client
import requests

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')
CORS(app, supports_credentials=True, origins=[
    "chrome-extension://*",
    "http://localhost:*",
    "https://leetcode.com",
    "https://*.leetcode.com"
])

# Configuration
NOTION_CLIENT_ID = os.getenv('NOTION_CLIENT_ID')
NOTION_CLIENT_SECRET = os.getenv('NOTION_CLIENT_SECRET')
NOTION_REDIRECT_URI = os.getenv('NOTION_REDIRECT_URI')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# Configure Gemini
genai.configure(api_key=GEMINI_API_KEY)

# Token storage file
TOKENS_FILE = 'user_tokens.json'

# Load existing tokens from file
def load_tokens():
    if os.path.exists(TOKENS_FILE):
        try:
            with open(TOKENS_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading tokens: {e}")
            return {}
    return {}

# Save tokens to file
def save_tokens():
    try:
        with open(TOKENS_FILE, 'w') as f:
            json.dump(user_tokens, f, indent=2)
    except Exception as e:
        print(f"Error saving tokens: {e}")

# Storage for user tokens (persisted to file)
user_tokens = load_tokens()


# ============================================
# NOTION OAUTH ROUTES
# ============================================

@app.route('/api/notion/connect', methods=['GET'])
def notion_connect():
    """
    Step 1 of OAuth: Redirect user to Notion's authorization page
    """
    # Get user_id from query params (sent by extension)
    user_id = request.args.get('user_id')
    if not user_id:
        return "Missing user_id parameter", 400

    # Store user_id in session so we can retrieve it in callback
    session['user_id'] = user_id

    # Generate a unique state for security (prevents CSRF attacks)
    state = str(uuid.uuid4())
    session['oauth_state'] = state

    # Build Notion OAuth URL
    auth_url = (
        f"https://api.notion.com/v1/oauth/authorize?"
        f"client_id={NOTION_CLIENT_ID}&"
        f"response_type=code&"
        f"owner=user&"
        f"redirect_uri={NOTION_REDIRECT_URI}&"
        f"state={state}"
    )

    return redirect(auth_url)


@app.route('/api/notion/callback', methods=['GET'])
def notion_callback():
    """
    Step 2 of OAuth: Notion redirects here with an authorization code
    Exchange the code for an access token
    """
    # Get the authorization code and state from query params
    code = request.args.get('code')
    state = request.args.get('state')

    # Verify state matches (security check)
    if state != session.get('oauth_state'):
        return "Invalid state parameter", 400

    # Exchange code for access token
    token_url = "https://api.notion.com/v1/oauth/token"
    auth_data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": NOTION_REDIRECT_URI
    }

    response = requests.post(
        token_url,
        auth=(NOTION_CLIENT_ID, NOTION_CLIENT_SECRET),
        json=auth_data
    )

    if response.status_code != 200:
        return f"Error getting token: {response.text}", 400

    token_data = response.json()
    access_token = token_data['access_token']
    workspace_id = token_data.get('workspace_id', 'unknown')

    # Get user ID from session (was set in /api/notion/connect)
    user_id = session.get('user_id')
    if not user_id:
        return "Session error: user_id not found", 400

    # Store the user's access token
    user_tokens[user_id] = {
        'access_token': access_token,
        'workspace_id': workspace_id,
        'database_id': None  # Will be created when first submission comes in
    }

    # Persist tokens to file
    save_tokens()

    # Return success page
    return """
    <html>
        <head><title>Connected!</title></head>
        <body style="font-family: sans-serif; text-align: center; padding: 50px;">
            <h1>✅ Successfully Connected to Notion!</h1>
            <p>You can close this window and return to LeetCode.</p>
            <p>Your submissions will now be tracked automatically.</p>
        </body>
    </html>
    """


# ============================================
# GEMINI LLM INTEGRATION
# ============================================

def analyze_code_with_gemini(code, problem_title):
    """
    Use Gemini to analyze the code and extract:
    1. Approach summary
    2. Time complexity
    3. Space complexity
    """
    model = genai.GenerativeModel('gemini-2.5-flash')

    prompt = f"""
Analyze this LeetCode solution for the problem "{problem_title}".

Code:
```
{code}
```

Provide:
1. A concise summary of the approach used (2-3 sentences)
2. Time complexity (e.g., O(n), O(n log n))
3. Space complexity (e.g., O(1), O(n))

Format your response as:
APPROACH: [your summary here]
TIME: [time complexity]
SPACE: [space complexity]
"""

    try:
        response = model.generate_content(prompt)
        text = response.text

        # Parse the response
        approach = ""
        time_complexity = "Not analyzed"
        space_complexity = "Not analyzed"

        for line in text.split('\n'):
            if line.startswith('APPROACH:'):
                approach = line.replace('APPROACH:', '').strip()
            elif line.startswith('TIME:'):
                time_complexity = line.replace('TIME:', '').strip()
            elif line.startswith('SPACE:'):
                space_complexity = line.replace('SPACE:', '').strip()

        return {
            'approach': approach,
            'time_complexity': time_complexity,
            'space_complexity': space_complexity
        }
    except Exception as e:
        print(f"Error calling Gemini: {e}")
        return {
            'approach': 'Error analyzing code',
            'time_complexity': 'N/A',
            'space_complexity': 'N/A'
        }


# ============================================
# NOTION DATABASE MANAGEMENT
# ============================================

def create_leetcode_database(notion, workspace_id):
    """
    Create a Notion database for LeetCode submissions
    First creates a parent page, then the database inside it
    """
    try:
        # Step 1: Create a parent page first
        print("Creating parent page for LeetCode Tracker...")
        parent_page = notion.pages.create(
            parent={"type": "workspace", "workspace": True},
            properties={
                "title": {
                    "title": [{"text": {"content": "LeetCode Tracker"}}]
                }
            }
        )
        parent_page_id = parent_page['id']
        print(f"✅ Parent page created! ID: {parent_page_id}")

        # Step 2: Create the database inside the parent page
        print("Creating LeetCode Submissions database...")
        database = notion.databases.create(
            parent={"type": "page_id", "page_id": parent_page_id},
            title=[{"type": "text", "text": {"content": "LeetCode Submissions"}}],
            properties={
                "Problem": {"title": {}},
                "Submission Link": {"url": {}},
                "Time Complexity": {"rich_text": {}},
                "Space Complexity": {"rich_text": {}},
                "Approach": {"rich_text": {}},
                "Code": {"rich_text": {}},
                "Date": {"date": {}}
            }
        )

        print(f"✅ Database created successfully! ID: {database['id']}")
        return database['id']
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        print(f"Error type: {type(e).__name__}")
        print(f"Error details: {str(e)}")
        return None


def add_submission_to_notion(notion, database_id, submission_data):
    """
    Add a new submission entry to the Notion database
    """
    try:
        notion.pages.create(
            parent={"database_id": database_id},
            properties={
                "Problem": {
                    "title": [{"text": {"content": submission_data['title']}}]
                },
                "Submission Link": {
                    "url": submission_data.get('submission_url', '')
                },
                "Time Complexity": {
                    "rich_text": [{"text": {"content": submission_data['time_complexity']}}]
                },
                "Space Complexity": {
                    "rich_text": [{"text": {"content": submission_data['space_complexity']}}]
                },
                "Approach": {
                    "rich_text": [{"text": {"content": submission_data['approach']}}]
                },
                "Code": {
                    "rich_text": [{"text": {"content": submission_data['code'][:2000]}}]  # Notion has char limits
                },
                "Date": {
                    "date": {"start": submission_data['timestamp']}
                }
            }
        )
        return True
    except Exception as e:
        print(f"Error adding to Notion: {e}")
        return False


# ============================================
# SUBMISSION ENDPOINT
# ============================================

@app.route('/api/new_submission', methods=['POST'])
def new_submission():
    """
    Receive a new LeetCode submission from the Chrome extension
    """
    data = request.json
    title = data.get('title')
    code = data.get('code')
    timestamp = data.get('timestamp')
    submission_url = data.get('submission_url', '')

    # For now, we'll use a simple user identification
    # In production, you'd authenticate the user properly
    user_id = request.headers.get('X-User-ID', 'default_user')

    if user_id not in user_tokens:
        return jsonify({'error': 'User not connected to Notion'}), 401

    # Get user's Notion token
    user_data = user_tokens[user_id]
    access_token = user_data['access_token']
    notion = Client(auth=access_token)

    # Create database if it doesn't exist
    if not user_data.get('database_id'):
        database_id = create_leetcode_database(notion, user_data['workspace_id'])
        user_tokens[user_id]['database_id'] = database_id
        save_tokens()  # Persist the database_id
    else:
        database_id = user_data['database_id']

    if not database_id:
        return jsonify({'error': 'Failed to create Notion database'}), 500

    # Analyze code with Gemini
    analysis = analyze_code_with_gemini(code, title)

    # Prepare submission data
    submission_data = {
        'title': title,
        'code': code,
        'timestamp': timestamp,
        'submission_url': submission_url,
        'approach': analysis['approach'],
        'time_complexity': analysis['time_complexity'],
        'space_complexity': analysis['space_complexity']
    }

    # Add to Notion
    success = add_submission_to_notion(notion, database_id, submission_data)

    if success:
        return jsonify({'message': 'Submission tracked successfully!'}), 200
    else:
        return jsonify({'error': 'Failed to add to Notion'}), 500


# ============================================
# USER STATUS ENDPOINT
# ============================================

@app.route('/api/user/status', methods=['GET'])
def user_status():
    """
    Check if a user has connected their Notion account
    """
    user_id = request.headers.get('X-User-ID')

    if not user_id:
        return jsonify({'connected': False, 'error': 'No user ID provided'}), 400

    # Check if user has a token stored
    is_connected = user_id in user_tokens and user_tokens[user_id].get('access_token') is not None

    return jsonify({
        'connected': is_connected,
        'user_id': user_id
    }), 200


# ============================================
# HEALTH CHECK
# ============================================

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy'}), 200


if __name__ == '__main__':
    app.run(debug=True, port=5000)
