import os
import logging
from sqlalchemy import create_engine, text

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///supply_chain.db")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)

def init_db():
    logger.info("Initializing database schemas...")
    is_sqlite = DATABASE_URL.startswith("sqlite")
    pk_type = "INTEGER PRIMARY KEY AUTOINCREMENT" if is_sqlite else "SERIAL PRIMARY KEY"

    with engine.begin() as conn:
        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS users (
                id {pk_type},
                username VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255),
                role VARCHAR(50) DEFAULT 'viewer',
                auth_provider VARCHAR(50) DEFAULT 'local',
                pki_edipi VARCHAR(255) UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS projects (
                id {pk_type},
                name VARCHAR(255) UNIQUE NOT NULL,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                owner_name VARCHAR(255),
                owner_email VARCHAR(255),
                alert_preferences VARCHAR(100),
                owner_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS dependencies (
                id {pk_type},
                project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
                name VARCHAR(255) NOT NULL,
                version VARCHAR(255) NOT NULL,
                ecosystem VARCHAR(100),
                last_scanned_at TIMESTAMP,
                UNIQUE(project_id, name, version)
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS vulnerabilities (
                id {pk_type},
                dependency_id INTEGER REFERENCES dependencies(id) ON DELETE CASCADE,
                vuln_id VARCHAR(255) NOT NULL,
                summary TEXT,
                details TEXT,
                severity VARCHAR(50),
                reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(dependency_id, vuln_id)
            )
        """))

        conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS system_settings (
                setting_key VARCHAR(100) PRIMARY KEY,
                setting_value VARCHAR(255) NOT NULL
            )
        """))

        settings_count = conn.execute(text("SELECT COUNT(*) FROM system_settings")).scalar()
        if settings_count == 0:
            defaults = [
                ("banner_text", "UNCLASSIFIED"),
                ("banner_color", "#10b981"),
                ("local_auth_enabled", "true"),
                ("saml_enabled", "false"),
                ("cac_enabled", "false"),
                ("webhook_url", ""),
                ("webhook_headers", '{"Content-Type": "application/json"}'),
                ("harbor_sync_enabled", "false"),
                ("harbor_url", "https://harbor.example.com"),
                ("harbor_user", "robot$monitor"),
                ("harbor_pass", "")
            ]
            for key, val in defaults:
                conn.execute(text("INSERT INTO system_settings (setting_key, setting_value) VALUES (:k, :v)"), {"k": key, "v": val})

    logger.info("Database initialized.")

def get_engine():
    return engine
