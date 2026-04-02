import os
import jwt
import bcrypt
import logging
import datetime
from functools import wraps
from flask import request, jsonify, g

JWT_ALGORITHM = "HS256"

logger = logging.getLogger(__name__)

ROLES = {
    "admin": ["read", "write", "delete"],
    "viewer": ["read"]
}

def encrypt_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def check_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def generate_token(user_id: int, username: str, role: str) -> str:
    payload = {
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=12),
        "iat": datetime.datetime.utcnow(),
        "sub": str(user_id),
        "username": username,
        "role": role
    }
    secret = os.getenv("JWT_SECRET", "super_secret_changeme_in_production")
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)

def extract_token_from_header():
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ")[1]
    return None

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = extract_token_from_header()
        if not token:
            return jsonify({"error": "Authentication token is missing."}), 401
        
        try:
            secret = os.getenv("JWT_SECRET", "super_secret_changeme_in_production")
            data = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
            g.user_id = data.get("sub")
            g.user_role = data.get("role")
            g.username = data.get("username")
        except jwt.ExpiredSignatureError as e:
            logger.error(f"Expired: {e}")
            return jsonify({"error": "Signature expired. Please log in again."}), 401
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid Token Error: {e}")
            return jsonify({"error": f"Invalid token: {e}"}), 401
        except Exception as e:
            logger.error(f"Unknown Decode Error: {e}")
            return jsonify({"error": f"Decode error: {e}"}), 401
            
        return f(*args, **kwargs)
    return decorated

def require_role(roles_list):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(g, "user_role") or g.user_role not in roles_list:
                return jsonify({"error": "Insufficient RBAC permissions."}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

def extract_cac_edipi():
    # Expect NGINX to proxy the client certificate
    # and verify it first using ssl_verify_client
    if request.headers.get("X-SSL-Client-Verify") != "SUCCESS":
        return None
        
    # Read the extracted DOD Root Subject
    user_upn = request.headers.get("X-SSL-Client-S-DN") 
    if user_upn:
        import re
        # Look for the DoD 10 digit EDIPI standard in the distinguished name
        match = re.search(r"\b(\d{10})\b", user_upn)
        if match:
            return match.group(1)
            
    return None
