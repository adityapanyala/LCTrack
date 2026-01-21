# app.py
import os
import requests
from flask import Flask, request, redirect, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

# Temporary in-memory storage (for dev)
user_data = {}  # user_id -> { token, database_id }

# Set these in your .env file
NOTION_CLIENT_ID = os.getenv("NOTION_CLIENT_ID")
NOTION_CLIENT_SECRET = os.getenv("NOTION_CLIENT_SECRET")

# IMPORTANT: set this exactly as registered in Notion (no trailing space, exact path)
REDIRECT_URI = "https://8d54f2e86463.ngrok-free.app/api/notion/oauth/callback"


@app.route("/api/notion/connect")
def connect_notion():
    auth_url = (
        "https://api.notion.com/v1/oauth/authorize?"
        f"client_id={NOTION_CLIENT_ID}"
        f"&response_type=code"
        f"&owner=user"
        f"&redirect_uri={REDIRECT_URI}"
    )
    # Debug: print the URL so you can verify it matches Notion
    print("Redirecting to Notion OAuth URL:\n", auth_url)
    return redirect(auth_url)


@app.route("/api/notion/oauth/callback")
def notion_oauth_callback():
    from urllib.parse import quote

    code = request.args.get("code")
    if not code:
        print("❌ Missing 'code' in callback. Query string:", request.query_string)
        return "Missing code", 400

    print("✅ Received OAuth code:", code)

    # Exchange code for token
    token_res = requests.post(
        "https://api.notion.com/v1/oauth/token",
        auth=(NOTION_CLIENT_ID, NOTION_CLIENT_SECRET),
        json={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
        },
    )

    print("🔄 Token response:", token_res.status_code, token_res.text)

    if token_res.status_code != 200:
        return jsonify({"error": "Token exchange failed", "details": token_res.text}), 400

    token_data = token_res.json()
    access_token = token_data["access_token"]
    user_id = token_data["owner"]["user"]["id"]
    workspace_name = token_data.get("workspace_name", "Unknown")

    # Prepare Notion API headers
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }

    # Step 1️⃣: Create a new page called "LeetCode Tracker"
    page_payload = {
    "parent": {"workspace": True},  # ✅ create in user's private workspace
    "properties": {
        "title": {"title": [{"type": "text", "text": {"content": "LeetCode Tracker"}}]}
    },
    "children": [
        {
            "object": "block",
            "type": "heading_1",
            "heading_1": {"rich_text": [{"type": "text", "text": {"content": "📘 LeetCode Submissions"}}]}
        }
    ],
    "icon": {"type": "emoji", "emoji": "🧠"},
    "cover": {
        "type": "external",
        "external": {
            "url": "https://www.notion.so/front-static/external-cover-gradient.svg"
        }
    },
}


    page_res = requests.post("https://api.notion.com/v1/pages", headers=headers, json=page_payload)
    page_data = page_res.json()
    print("📄 Page creation response:", page_data)

    if page_res.status_code not in (200, 201):
        return jsonify({"error": "Page creation failed", "details": page_data}), 400

    page_id = page_data["id"]

    # Step 2️⃣: Create a database inside that page
    db_payload = {
        "parent": {"type": "page_id", "page_id": page_id},
        "title": [{"type": "text", "text": {"content": "LeetCode Tracker DB"}}],
        "properties": {
            "Problem": {"title": {}},
            "Difficulty": {"select": {"options": [
                {"name": "Easy", "color": "green"},
                {"name": "Medium", "color": "yellow"},
                {"name": "Hard", "color": "red"},
            ]}},
            "Language": {"select": {"options": [
                {"name": "Java"},
                {"name": "Python"},
                {"name": "C++"},
                {"name": "JavaScript"},
            ]}},
            "Runtime": {"rich_text": {}},
            "Memory": {"rich_text": {}},
            "Timestamp": {"date": {}},
            "Code": {"rich_text": {}},
        },
    }

    db_res = requests.post("https://api.notion.com/v1/databases", headers=headers, json=db_payload)
    db_data = db_res.json()
    print("📘 Database creation response:", db_data)

    if db_res.status_code not in (200, 201):
        return jsonify({"error": "Database creation failed", "details": db_data}), 400

    db_id = db_data["id"]

    # Store user info (in-memory for now)
    user_data[user_id] = {"token": access_token, "database_id": db_id}

    # Redirect user to their new page
    notion_url = f"https://www.notion.so/{page_id.replace('-', '')}"
    print(f"✅ Created Notion page and DB for user {user_id} in workspace '{workspace_name}'")
    print("Redirecting to:", notion_url)
    return redirect(notion_url)




@app.route("/api/new_submission", methods=["POST"])
def new_submission():
    data = request.get_json()
    print("Submission received:", data)

    if not user_data:
        return jsonify({"error": "No Notion users connected yet"}), 400

    # For demo: pick the first connected user
    user_id = list(user_data.keys())[0]
    token = user_data[user_id]["token"]
    db_id = user_data[user_id]["database_id"]

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }

    notion_payload = {
        "parent": {"database_id": db_id},
        "properties": {
            "Problem": {"title": [{"text": {"content": data.get("title", "Unknown")}}]},
            "Timestamp": {"date": {"start": data.get("timestamp")}},
            "Code": {"rich_text": [{"text": {"content": data.get("code", "")[:1800]}}]},
        },
    }

    res = requests.post("https://api.notion.com/v1/pages", headers=headers, json=notion_payload, timeout=10)
    print("Added to Notion:", res.status_code, res.text)
    try:
        notion_json = res.json()
    except Exception:
        notion_json = {"raw": res.text}
    return jsonify({"status": res.status_code, "notion_response": notion_json})


if __name__ == "__main__":
    # for local dev; if using ngrok, ngrok forwards to this port
    app.run(port=5000, debug=True)
