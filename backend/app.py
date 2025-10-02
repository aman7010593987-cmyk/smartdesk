import socket
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO
from datetime import datetime
import sqlite3
import os

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

DB_FILE = "helpdesk.db"

# ----------------------
# Database Setup
# ----------------------
def init_db():
    if not os.path.exists(DB_FILE):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        # Tickets table
        c.execute('''
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            empid TEXT,
            email TEXT,
            category TEXT,
            subcategory TEXT,
            description TEXT,
            location TEXT,
            status TEXT,
            created_at TEXT
        )
        ''')
        # Knowledge base table
        c.execute('''
        CREATE TABLE knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            content TEXT,
            keywords TEXT
        )
        ''')
        # Insert initial KB data
        kb_data = [
            ("Password Reset", "Reset via corporate portal: Go to https://intranet.pgcil.in/password-reset and follow instructions.", "password,reset"),
            ("VPN Access", "Use VPN client: Install from https://intranet.pgcil.in/vpn-download, open app, enter credentials, click Connect.", "vpn"),
            ("Outlook Issues", "Clear cache, restart Outlook, re-login. Guide: https://intranet.pgcil.in/outlook-guide", "outlook,mail"),
            ("Software Installation", "Submit software request via https://intranet.pgcil.in/software-request", "software,install"),
            ("Network Issue", "Check cables, WiFi, router restart. VPN may need reconnecting. Guide: https://intranet.pgcil.in/network-troubleshoot", "network,internet")
        ]
        c.executemany('INSERT INTO knowledge (title, content, keywords) VALUES (?, ?, ?)', kb_data)
        conn.commit()
        conn.close()

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

# Initialize DB if not exists
init_db()

# ----------------------
# Chatbot API
# ----------------------
@app.route("/chatbot", methods=["POST"])
def chatbot():
    data = request.json
    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"reply": "❌ Please enter a valid message."})

    msg_lower = user_message.lower()

    greetings = ["hi", "hello", "hey", "hii", "good morning", "good afternoon", "good evening"]
    if msg_lower in greetings:
        return jsonify({"reply": "👋 Hello! How can I assist you today?"})

    if len(user_message) < 3:
        return jsonify({"reply": "❌ Please enter a more descriptive query."})

    conn = get_db_connection()
    kb_list = conn.execute("SELECT * FROM knowledge").fetchall()
    for kb in kb_list:
        keywords = kb["keywords"].split(",")
        if any(keyword.strip() in msg_lower for keyword in keywords):
            conn.close()
            return jsonify({"reply": f"✅ Solution: {kb['content']}"})

    ticket = {
        "name": data.get("name", "Anonymous"),
        "empid": data.get("empid", "-"),
        "email": data.get("email", "-"),
        "category": "General",
        "subcategory": "Chatbot Escalation",
        "description": user_message,
        "location": "-",
        "status": "Open",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    c = conn.cursor()
    c.execute('''
        INSERT INTO tickets (name, empid, email, category, subcategory, description, location, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (ticket["name"], ticket["empid"], ticket["email"], ticket["category"], ticket["subcategory"],
          ticket["description"], ticket["location"], ticket["status"], ticket["created_at"]))
    conn.commit()
    ticket_id = c.lastrowid
    conn.close()

    socketio.emit("ticket_update", {**ticket, "id": ticket_id})
    return jsonify({"reply": f"⚠️ No solution found. A ticket has been created with ID #{ticket_id} for further assistance."})

# ----------------------
# Ticket APIs
# ----------------------
@app.route("/tickets", methods=["GET"])
def get_tickets():
    conn = get_db_connection()
    tickets = conn.execute("SELECT * FROM tickets").fetchall()
    conn.close()
    return jsonify([dict(t) for t in tickets])

@app.route("/tickets", methods=["POST"])
def create_ticket():
    data = request.json
    ticket = {
        "name": data.get("name", "Anonymous"),
        "empid": data.get("empid", "-"),
        "email": data.get("email", "-"),
        "category": data.get("category", "-"),
        "subcategory": data.get("subcategory", "-"),
        "description": data.get("description", ""),
        "location": data.get("location", "-"),
        "status": "Open",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO tickets (name, empid, email, category, subcategory, description, location, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (ticket["name"], ticket["empid"], ticket["email"], ticket["category"], ticket["subcategory"],
          ticket["description"], ticket["location"], ticket["status"], ticket["created_at"]))
    conn.commit()
    ticket_id = c.lastrowid
    conn.close()

    socketio.emit("ticket_update", {**ticket, "id": ticket_id})
    return jsonify({"message": "Ticket created successfully", "ticket": {**ticket, "id": ticket_id}})

@app.route("/tickets/<int:ticket_id>", methods=["DELETE"])
def delete_ticket(ticket_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": f"Ticket #{ticket_id} deleted successfully"})

@app.route("/tickets", methods=["DELETE"])
def delete_all_tickets():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM tickets")
    conn.commit()
    conn.close()
    return jsonify({"message": "All tickets deleted successfully"})

# ----------------------
# Knowledge Base API
# ----------------------
@app.route("/knowledge", methods=["GET"])
def get_knowledge():
    conn = get_db_connection()
    # Order by creation (id ascending)
    kb_list = conn.execute("SELECT * FROM knowledge ORDER BY id ASC").fetchall()
    conn.close()
    return jsonify([dict(k) for k in kb_list])

# ----------------------
# Find free port automatically
# ----------------------
def find_free_port(start_port=5000, max_port=5100):
    for port in range(start_port, max_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    raise RuntimeError("No free port available in range 5000-5100")

# ----------------------
# Run Flask + SocketIO
# ----------------------
if __name__ == "__main__":
    free_port = find_free_port()
    print(f"Starting server on port {free_port}")
    socketio.run(app, host="127.0.0.1", port=free_port, debug=True)
