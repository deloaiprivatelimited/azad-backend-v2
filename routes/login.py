from flask import Blueprint, request, jsonify, current_app
import datetime
import jwt

auth_bp = Blueprint('auth', __name__)

# Demo credentials
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "password123"

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    if email != DEMO_EMAIL or password != DEMO_PASSWORD:
        return jsonify({"error": "Invalid credentials"}), 401

    expiry = datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    payload = {
        "sub": email,
        "iat": datetime.datetime.utcnow(),
        "exp": expiry
    }

    secret = current_app.config.get("SECRET_KEY", "change-me")
    token = jwt.encode(payload, secret, algorithm="HS256")

    if isinstance(token, bytes):
        token = token.decode("utf-8")

    return jsonify({
        "token": token,
        "expires_in": 120
    }), 200
