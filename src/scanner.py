import time
import requests
import logging
from sqlalchemy import text
from .db import get_engine
from .alerter import send_alert

logger = logging.getLogger(__name__)

def scan_database():
    logger.info("Starting vulnerability scan cycle...")
    engine = get_engine()
    inserted_count = 0
    errors = []
    
    try:
        with engine.begin() as conn:
            rows = conn.execute(text("""
                SELECT d.id as dep_id, d.name as dep_name, d.version, d.ecosystem, 
                       p.name as proj_name, p.owner_name, p.owner_email, p.alert_preferences
                FROM dependencies d
                JOIN projects p ON d.project_id = p.id
            """)).mappings().all()

            for row in rows:
                if row['ecosystem'] and row['ecosystem'] != 'unknown':
                    try:
                        response = requests.post('https://api.osv.dev/v1/query', json={
                            "package": {
                                "name": row['dep_name'],
                                "ecosystem": row['ecosystem']
                            },
                            "version": row['version']
                        }, timeout=10)
                        
                        data = response.json()
                        
                        if data and 'vulns' in data:
                            for vuln in data['vulns']:
                                vuln_id = vuln.get('id')
                                summary = vuln.get('summary', '')
                                details = vuln.get('details', '')
                                
                                severity = 'UNKNOWN'
                                if 'database_specific' in vuln and 'severity' in vuln['database_specific']:
                                    severity = vuln['database_specific']['severity']
                                elif 'severity' in vuln and len(vuln['severity']) > 0 and 'score' in vuln['severity'][0]:
                                    severity = vuln['severity'][0]['score']

                                existing = conn.execute(
                                    text("SELECT id FROM vulnerabilities WHERE dependency_id = :dep_id AND vuln_id = :vuln_id"),
                                    {"dep_id": row['dep_id'], "vuln_id": vuln_id}
                                ).scalar()
                                
                                if not existing:
                                    conn.execute(text("""
                                        INSERT INTO vulnerabilities (dependency_id, vuln_id, summary, details, severity)
                                        VALUES (:dep_id, :vuln_id, :summary, :details, :severity)
                                    """), {
                                        "dep_id": row['dep_id'],
                                        "vuln_id": vuln_id,
                                        "summary": summary,
                                        "details": details,
                                        "severity": severity
                                    })
                                    
                                    vulnerability = {"vuln_id": vuln_id, "summary": summary, "details": details, "severity": severity}
                                    dependency = {"name": row['dep_name'], "version": row['version']}
                                    project = {
                                        "name": row['proj_name'],
                                        "owner_name": row['owner_name'],
                                        "owner_email": row['owner_email'],
                                        "alert_preferences": row['alert_preferences']
                                    }
                                    
                                    send_alert(vulnerability, dependency, project)
                                    inserted_count += 1
                        
                        conn.execute(text("UPDATE dependencies SET last_scanned_at = CURRENT_TIMESTAMP WHERE id = :dep_id"), {"dep_id": row['dep_id']})
                        time.sleep(0.2)  # Refrain from hitting OSV API too fast
                    except Exception as e:
                        errors.append(str(e))
                        logger.error(f"OSV API error for {row['dep_name']}@{row['version']}: {e}")
                        
        logger.info("Scan cycle complete.")
        return {"inserted": inserted_count, "errors": errors}
    except Exception as e:
        logger.error(f"Failed to query database for scanning: {e}")
        return {"inserted": inserted_count, "errors": ["DB Error: " + str(e)]}
