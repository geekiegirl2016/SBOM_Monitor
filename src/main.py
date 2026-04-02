import os
import logging
import yaml
from flask import Flask, request, jsonify, send_from_directory, g
from flask_swagger_ui import get_swaggerui_blueprint
from sqlalchemy import text
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from .db import init_db, get_engine
from .scanner import scan_database
from .harbor_sync import sync_harbor_sboms
from .auth import encrypt_password, check_password, generate_token, token_required, require_role, extract_cac_edipi

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Vue assets path
frontend_dist = os.path.join(os.path.dirname(__file__), "../frontend/dist")

app = Flask(__name__, static_folder=os.path.join(frontend_dist, "assets"))

# Setup Swagger UI
SWAGGER_URL = '/api/docs'
API_URL = '/api/swagger.yaml'
swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={'app_name': "Supply Chain Monitoring API"}
)
app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)

@app.route("/api/swagger.yaml")
def serve_swagger_yaml():
    return send_from_directory(os.path.dirname(__file__), 'swagger.yaml')

def startup_tasks():
    init_db()
    
    logger.info("Bootstrapping self-monitoring...")
    try:
        from sqlalchemy import text
        engine = get_engine()
        with engine.begin() as conn:
            proj_id = conn.execute(
                text("INSERT INTO projects (name, owner_name) VALUES ('SBOM Monitor (Self)', 'System') ON CONFLICT (name) DO UPDATE SET last_updated = CURRENT_TIMESTAMP RETURNING id")
            ).scalar()
            
            if not proj_id:
                proj_id = conn.execute(text("SELECT id FROM projects WHERE name = 'SBOM Monitor (Self)'")).scalar()

            if os.path.exists('requirements.txt'):
                with open('requirements.txt', 'r') as f:
                    for line in f:
                        line = line.strip()
                        if '==' in line:
                            name, version = line.split('==', 1)
                            conn.execute(text("""
                                INSERT INTO dependencies (project_id, name, version, ecosystem)
                                VALUES (:pid, :name, :version, 'PyPI')
                                ON CONFLICT DO NOTHING
                            """), {"pid": proj_id, "name": name.strip(), "version": version.strip()})
            
            import json
            package_json_path = os.path.join(os.path.dirname(__file__), "../frontend/package.json")
            if os.path.exists(package_json_path):
                with open(package_json_path, 'r') as f:
                    data = json.load(f)
                    deps = {**data.get('dependencies', {}), **data.get('devDependencies', {})}
                    for name, version in deps.items():
                        clean_version = version.replace('^', '').replace('~', '')
                        conn.execute(text("""
                            INSERT INTO dependencies (project_id, name, version, ecosystem)
                            VALUES (:pid, :name, :version, 'npm')
                            ON CONFLICT DO NOTHING
                        """), {"pid": proj_id, "name": name, "version": clean_version})
            
            # Bootstrap Default Administrator
            admin_id = conn.execute(text("SELECT id FROM users WHERE username = 'admin'")).scalar()
            if not admin_id:
                logger.info("Generating default admin account...")
                conn.execute(text("""
                    INSERT INTO users (username, password_hash, role, auth_provider)
                    VALUES ('admin', :pw, 'admin', 'local')
                """), {"pw": encrypt_password("admin_changeme")})
                
    except Exception as e:
        logger.error(f"Failed to bootstrap self-monitoring: {e}")

    cron_interval = int(os.getenv("SCAN_INTERVAL_HOURS", "4"))
    scheduler = BackgroundScheduler()
    scheduler.add_job(scan_database, 'interval', hours=cron_interval)
    scheduler.add_job(sync_harbor_sboms, 'interval', minutes=15)
    scheduler.start()
    logger.info(f"Vulnerability scanner and Harbor Sync scheduled.")
    
    if os.getenv("SCAN_ON_STARTUP", "true").lower() == "true":
        scheduler.add_job(scan_database)

try:
    # Ensure startup runs only once when gunicorn loads
    startup_tasks()
except Exception as e:
    logger.error(f"Error during startup: {e}")

@app.route("/api/config", methods=["GET"])
def get_config():
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT setting_key, setting_value FROM system_settings")).fetchall()
        config = {r[0]: r[1] for r in rows}
        
    return jsonify({
        "local_auth_enabled": config.get("local_auth_enabled", "true").lower() == "true",
        "saml_enabled": config.get("saml_enabled", "false").lower() == "true",
        "cac_enabled": config.get("cac_enabled", "false").lower() == "true",
        "banner_text": config.get("banner_text", ""),
        "banner_color": config.get("banner_color", "#ef4444")
    })

@app.route("/api/login", methods=["POST"])
def login_local():
    if os.getenv("LOCAL_AUTH_ENABLED", "true").lower() != "true":
        # Fallback check against DB in case env var isn't used
        engine = get_engine()
        with engine.connect() as conn:
            enabled = conn.execute(text("SELECT setting_value FROM system_settings WHERE setting_key = 'local_auth_enabled'")).scalar()
            if enabled and enabled.lower() != "true":
                return jsonify({"error": "Local authentication is disabled"}), 403
        
    payload = request.get_json()
    username = payload.get("username", "").strip()
    password = payload.get("password", "")
    
    engine = get_engine()
    with engine.connect() as conn:
        user = conn.execute(text("SELECT id, username, password_hash, role FROM users WHERE username = :u AND auth_provider = 'local'"), {"u": username}).mappings().first()
        
        if user and check_password(password, user['password_hash']):
            token = generate_token(user['id'], user['username'], user['role'])
            return jsonify({"token": token, "user": {"id": user['id'], "username": user['username'], "role": user['role']}})
            
    return jsonify({"error": "Invalid credentials"}), 401

@app.route("/api/cac-login", methods=["POST", "GET"])
def login_cac():
    if os.getenv("CAC_ENABLED", "false").lower() != "true":
        return jsonify({"error": "CAC authentication is disabled"}), 403
        
    edipi = extract_cac_edipi()
    if not edipi:
        return jsonify({"error": "No valid DoD SmartCard certificate provided by reverse proxy"}), 401
        
    engine = get_engine()
    with engine.connect() as conn:
        user = conn.execute(text("SELECT id, username, role FROM users WHERE pki_edipi = :edipi"), {"edipi": edipi}).mappings().first()
        if user:
            token = generate_token(user['id'], user['username'], user['role'])
            return jsonify({"token": token, "user": {"id": user['id'], "username": user['username'], "role": user['role']}})
            
    return jsonify({"error": "Certificate valid but EDIPI not registered to any user."}), 401

@app.route("/api/sbom", methods=["POST"])
@token_required
def register_sbom():
    payload = request.get_json()
    project_name = request.args.get("project")
    if not project_name:
        metadata = payload.get("metadata", {}).get("component", {})
        project_name = metadata.get("name", "unknown_project")
        
    components = payload.get("components")
    if not components:
        return jsonify({"error": "Invalid SBOM format. 'components' array is required."}), 400

    engine = get_engine()
    
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO projects (name, last_updated) 
            VALUES (:name, CURRENT_TIMESTAMP)
            ON CONFLICT (name) DO UPDATE SET last_updated = CURRENT_TIMESTAMP
        """), {"name": project_name})
        
        project_id = conn.execute(
            text("SELECT id FROM projects WHERE name = :name"), 
            {"name": project_name}
        ).scalar()
        
        if not project_id:
            return jsonify({"error": "Failed to locate project after insert."}), 500
        
        deps_to_insert = []
        for comp in components:
            name = comp.get("name")
            version = comp.get("version")
            if name and version:
                ecosystem = 'unknown'
                purl = comp.get("purl", "")
                if 'pkg:npm' in purl: ecosystem = 'npm'
                elif 'pkg:pypi' in purl: ecosystem = 'PyPI'
                elif 'pkg:golang' in purl: ecosystem = 'Go'
                elif 'pkg:maven' in purl: ecosystem = 'Maven'
                elif 'pkg:cargo' in purl: ecosystem = 'crates.io'
                
                deps_to_insert.append({
                    "project_id": project_id,
                    "name": name,
                    "version": version,
                    "ecosystem": ecosystem
                })
                
        if deps_to_insert:
            conn.execute(text("""
                INSERT INTO dependencies (project_id, name, version, ecosystem) 
                VALUES (:project_id, :name, :version, :ecosystem)
                ON CONFLICT (project_id, name, version) DO NOTHING
            """), deps_to_insert)
            
    return jsonify({
        "message": "SBOM processed successfully",
        "project": project_name,
        "component_count": len(components)
    })

@app.route("/api/projects", methods=["GET"])
@token_required
def get_projects():    
    engine = get_engine()
    with engine.connect() as conn:
        # Viewer accounts only see projects they own
        if g.user_role == 'viewer':
            rows = conn.execute(text("""
                SELECT p.id, p.name, p.last_updated, p.owner_name, p.owner_email, p.alert_preferences, p.owner_user_id, COUNT(v.id) as vuln_count
                FROM projects p
                LEFT JOIN dependencies d ON p.id = d.project_id
                LEFT JOIN vulnerabilities v ON d.id = v.dependency_id
                WHERE p.owner_user_id = :uid
                GROUP BY p.id, p.name, p.last_updated, p.owner_name, p.owner_email, p.alert_preferences, p.owner_user_id
                ORDER BY p.last_updated DESC
            """), {"uid": g.user_id}).mappings().all()
        else: # Admin sees all
            rows = conn.execute(text("""
                SELECT p.id, p.name, p.last_updated, p.owner_name, p.owner_email, p.alert_preferences, p.owner_user_id, COUNT(v.id) as vuln_count
                FROM projects p
                LEFT JOIN dependencies d ON p.id = d.project_id
                LEFT JOIN vulnerabilities v ON d.id = v.dependency_id
                GROUP BY p.id, p.name, p.last_updated, p.owner_name, p.owner_email, p.alert_preferences, p.owner_user_id
                ORDER BY p.last_updated DESC
            """)).mappings().all()
            
        return jsonify([dict(row) for row in rows])

@app.route("/api/projects/<int:project_id>", methods=["GET"])
@token_required
def get_project_details(project_id):
    engine = get_engine()
    with engine.connect() as conn:
        project = conn.execute(
            text("SELECT * FROM projects WHERE id = :id"), 
            {"id": project_id}
        ).mappings().first()
        
        if not project:
            return jsonify({"error": "Project not found"}), 404
            
        deps = conn.execute(text("""
            SELECT d.id as dep_id, d.name, d.version, d.ecosystem, d.last_scanned_at,
                   v.vuln_id, v.severity, v.summary
            FROM dependencies d
            LEFT JOIN vulnerabilities v ON d.id = v.dependency_id
            WHERE d.project_id = :project_id
        """), {"project_id": project_id}).mappings().all()
        
        res = dict(project)
        res['components'] = [dict(d) for d in deps]
        return jsonify(res)

@app.route("/api/projects/<int:project_id>", methods=["PUT"])
@token_required
@require_role(["admin"])
def update_project(project_id):
    payload = request.get_json()
    owner_name = payload.get("owner_name")
    owner_email = payload.get("owner_email")
    alert_preferences = payload.get("alert_preferences")
    owner_user_id = payload.get("owner_user_id")

    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("""
            UPDATE projects 
            SET owner_name = :owner_name, owner_email = :owner_email, alert_preferences = :alert_preferences, owner_user_id = :owner_user_id
            WHERE id = :id
        """), {
            "owner_name": owner_name, 
            "owner_email": owner_email, 
            "alert_preferences": alert_preferences, 
            "owner_user_id": owner_user_id,
            "id": project_id
        })
    return jsonify({"message": "Project settings updated successfully."})

@app.route("/api/projects/<int:project_id>", methods=["DELETE"])
@token_required
@require_role(["admin"])
def delete_project(project_id):
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM projects WHERE id = :id"), {"id": project_id})
    return jsonify({"message": "Project deleted successfully."})

@app.route("/api/users", methods=["GET"])
@token_required
@require_role(["admin"])
def get_users():
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, username, role, auth_provider, pki_edipi, created_at FROM users")).mappings().all()
        return jsonify([dict(row) for row in rows])

@app.route("/api/users", methods=["POST"])
@token_required
@require_role(["admin"])
def create_user():
    payload = request.get_json()
    username = payload.get("username")
    password = payload.get("password")
    role = payload.get("role", "viewer")
    
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
        
    pw_hash = encrypt_password(password)
    engine = get_engine()
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO users (username, password_hash, role, auth_provider)
                VALUES (:u, :pw, :r, 'local')
            """), {"u": username, "pw": pw_hash, "r": role})
        return jsonify({"message": "User created successfully."})
    except Exception as e:
        return jsonify({"error": "User already exists or database error"}), 400

@app.route("/api/users/<int:user_id>", methods=["DELETE"])
@token_required
@require_role(["admin"])
def delete_user(user_id):
    if user_id == g.user_id:
        return jsonify({"error": "Cannot delete yourself"}), 400
        
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
    return jsonify({"message": "User deleted successfully."})

@app.route("/api/users/password", methods=["PUT"])
@token_required
def update_password():
    payload = request.get_json()
    old_password = payload.get("old_password")
    new_password = payload.get("new_password")
    
    if not old_password or not new_password:
        return jsonify({"error": "Missing old or new password strings."}), 400
        
    engine = get_engine()
    with engine.connect() as conn:
        # Verify old password
        user = conn.execute(text("SELECT password_hash, auth_provider FROM users WHERE id = :id"), {"id": g.user_id}).mappings().first()
        
        if not user or user["auth_provider"] != "local":
            return jsonify({"error": "Identity does not support local password rotation."}), 400
            
        if not check_password(old_password, user["password_hash"]):
            return jsonify({"error": "Active password verification failed."}), 403
            
    # Hash new password and commit
    new_hash = encrypt_password(new_password)
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET password_hash = :hash WHERE id = :id"), {"hash": new_hash, "id": g.user_id})
        
    return jsonify({"message": "Cryptographic rotational successful."})

@app.route("/api/settings", methods=["GET"])
@token_required
@require_role(["admin"])
def get_admin_settings():
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT setting_key, setting_value FROM system_settings")).fetchall()
        return jsonify({r[0]: r[1] for r in rows})

@app.route("/api/settings", methods=["PUT"])
@token_required
@require_role(["admin"])
def update_admin_settings():
    payload = request.get_json()
    engine = get_engine()
    with engine.begin() as conn:
        for key, value in payload.items():
            conn.execute(text("""
                INSERT INTO system_settings (setting_key, setting_value)
                VALUES (:k, :v)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
            """), {"k": key, "v": str(value)})
    return jsonify({"message": "Settings updated successfully."})

@app.route("/api/scan", methods=["POST"])
@token_required
@require_role(["admin"])
def force_scan():
    try:
        inserted = scan_database()
        return jsonify({"message": "Force scan completed successfully", "inserted": inserted})
    except Exception as e:
        logger.error(f"Force scan failed: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_vue_app(path):
    if path != "" and os.path.exists(os.path.join(frontend_dist, path)):
        return send_from_directory(frontend_dist, path)
    else:
        return send_from_directory(frontend_dist, 'index.html')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
