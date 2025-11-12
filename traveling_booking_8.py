import streamlit as st
import pandas as pd
from pymongo import MongoClient
import json
import hashlib
import os

# ---------------------------------------------
# Page Configuration
# ---------------------------------------------
st.set_page_config(page_title="✈️ Travel Booking Portal", layout="wide")

# ---------------------------------------------
# Local file paths
# ---------------------------------------------
USERS_FILE = "data/users.json"
TICKETS_FILE = "data/sample_tickets.json"

# ---------------------------------------------
# Helper Functions
# ---------------------------------------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def load_json(filepath):
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            return json.load(f)
    return []

def save_json(filepath, data):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

# ---------------------------------------------
# MongoDB Connection
# ---------------------------------------------
def get_db():
    if "mongo" in st.secrets:
        client = MongoClient(st.secrets["mongo"]["uri"])
        return client[st.secrets["mongo"]["database"]]
    return None

db = get_db()

# ---------------------------------------------
# User & Ticket Management
# ---------------------------------------------
def verify_user(username, password):
    hashed = hash_password(password)
    if db:
        user = db.users.find_one({"username": username})
        if user and user["password"] == hashed:
            return user
    else:
        users = load_json(USERS_FILE)
        for user in users:
            if user["username"] == username and user["password"] == hashed:
                return user
    return None

def add_user(username, password, role="user"):
    hashed = hash_password(password)
    if db:
        if db.users.find_one({"username": username}):
            return False
        db.users.insert_one({"username": username, "password": hashed, "role": role})
        return True
    else:
        users = load_json(USERS_FILE)
        if any(u["username"] == username for u in users):
            return False
        users.append({"username": username, "password": hashed, "role": role})
        save_json(USERS_FILE, users)
        return True

def get_users():
    if db:
        return list(db.users.find({"role": "user"}))
    else:
        return [u for u in load_json(USERS_FILE) if u["role"] == "user"]

def initialize_admin():
    if db:
        if db.users.count_documents({"role": "admin"}) == 0:
            db.users.insert_one({
                "username": "admin",
                "password": hash_password("admin123"),
                "role": "admin"
            })
    else:
        users = load_json(USERS_FILE)
        if not any(u["role"] == "admin" for u in users):
            users.append({"username": "admin", "password": hash_password("admin123"), "role": "admin"})
            save_json(USERS_FILE, users)

def initialize_default_accounts():
    """Add default admin and user accounts"""
    add_user("ayushman", "87654321", role="admin")
    add_user("priyanshu", "12345678", role="user")

def initialize_sample_tickets():
    """Add sample tickets locally if none exist"""
    default_tickets = [
        {"destination": "Paris", "price": 1200.0},
        {"destination": "New York", "price": 900.0},
        {"destination": "Tokyo", "price": 1500.0},
        {"destination": "Sydney", "price": 1800.0},
        {"destination": "London", "price": 1100.0},
    ]
    if db:
        if db.tickets.count_documents({}) == 0:
            db.tickets.insert_many(default_tickets)
    else:
        tickets = load_json(TICKETS_FILE)
        if not tickets:
            save_json(TICKETS_FILE, default_tickets)

def get_tickets():
    if db:
        return list(db.tickets.find())
    else:
        return load_json(TICKETS_FILE)

def add_ticket(destination, price):
    ticket = {"destination": destination, "price": price}
    if db:
        db.tickets.insert_one(ticket)
    else:
        tickets = load_json(TICKETS_FILE)
        tickets.append(ticket)
        save_json(TICKETS_FILE, tickets)

def delete_ticket(destination):
    if db:
        db.tickets.delete_one({"destination": destination})
    else:
        tickets = load_json(TICKETS_FILE)
        tickets = [t for t in tickets if t["destination"] != destination]
        save_json(TICKETS_FILE, tickets)

# ---------------------------------------------
# Initialize Admin, Users & Tickets
# ---------------------------------------------
initialize_admin()
initialize_default_accounts()
initialize_sample_tickets()

# ---------------------------------------------
# Session State
# ---------------------------------------------
if "user" not in st.session_state:
    st.session_state.user = None

# ---------------------------------------------
# LOGIN PAGE
# ---------------------------------------------
def login_page():
    st.title("🔐 Travel Booking Portal Login")
    tab1, tab2 = st.tabs(["User Login", "Admin Login"])

    # User login
    with tab1:
        uname = st.text_input("Username", key="user_uname")
        passwd = st.text_input("Password", type="password", key="user_pass")
        if st.button("Login as User"):
            user = verify_user(uname, passwd)
            if user and user["role"] == "user":
                st.session_state.user = user
                st.success(f"Welcome, {user['username']}!")
                st.rerun()
            else:
                st.error("Invalid credentials or not a user account.")

    # Admin login
    with tab2:
        admin_name = st.text_input("Admin Username", key="admin_uname")
        admin_pass = st.text_input("Admin Password", type="password", key="admin_pass")
        if st.button("Login as Admin"):
            admin = verify_user(admin_name, admin_pass)
            if admin and admin["role"] == "admin":
                st.session_state.user = admin
                st.success(f"Welcome Admin, {admin['username']}!")
                st.rerun()
            else:
                st.error("Invalid credentials or not an admin account.")

# ---------------------------------------------
# ADMIN PORTAL
# ---------------------------------------------
def admin_portal():
    st.title("⚙️ Admin Dashboard")
    tab1, tab2 = st.tabs(["Manage Users", "Manage Tickets"])

    # User management
    with tab1:
        st.subheader("👤 Create New User")
        new_user = st.text_input("New Username")
        new_pass = st.text_input("New Password", type="password")
        if st.button("Create User"):
            if add_user(new_user, new_pass):
                st.success(f"User '{new_user}' created successfully!")
            else:
                st.warning("User already exists!")

        st.subheader("📋 Existing Users")
        users = get_users()
        if users:
            df = pd.DataFrame(users)
            st.table(df[["username"]])
        else:
            st.info("No users found.")

    # Ticket management
    with tab2:
        st.subheader("🎫 Manage Tickets")
        dest = st.text_input("Destination")
        price = st.number_input("Price ($)", min_value=0.0)
        if st.button("Add Ticket"):
            if dest.strip():
                add_ticket(dest.strip(), price)
                st.success("Ticket added successfully!")
                st.rerun()
            else:
                st.warning("Please enter a destination name.")

        tickets = get_tickets()
        if tickets:
            for t in tickets:
                col1, col2, col3 = st.columns([3,2,1])
                with col1: st.write(f"✈️ **{t['destination']}**")
                with col2: st.write(f"💰 ${t['price']}")
                with col3:
                    if st.button("🗑 Delete", key=f"del_{t['destination']}"):
                        delete_ticket(t['destination'])
                        st.warning(f"Deleted {t['destination']}")
                        st.rerun()
        else:
            st.info("No tickets available.")

# ---------------------------------------------
# USER PORTAL
# ---------------------------------------------
def user_portal():
    st.title("🧳 Welcome to the Travel Booking Portal")
    tickets = get_tickets()
    if not tickets:
        st.info("No tickets available yet. Check back later!")
        return

    for t in tickets:
        col1, col2, col3 = st.columns([3,2,1])
        with col1: st.markdown(f"### {t['destination']}")
        with col2: st.write(f"💰 Price: ${t['price']}")
        with col3:
            if st.button("Buy Ticket ✈️", key=f"buy_{t['destination']}"):
                st.success(f"🎉 Ticket to {t['destination']} bought successfully!")
                st.balloons()

# ---------------------------------------------
# MAIN APP LOGIC
# ---------------------------------------------
if not st.session_state.user:
    login_page()
else:
    user = st.session_state.user
    st.sidebar.write(f"👤 Logged in as: **{user['username']}** ({user['role']})")
    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.rerun()

    if user["role"] == "admin":
        admin_portal()
    else:
        user_portal()
