import os
import smtplib
from email.message import EmailMessage
import requests
import logging
import base64

logger = logging.getLogger(__name__)

def send_alert(vulnerability, dependency, project):
    destination = project.get("alert_preferences")
    if not destination:
        destination = os.getenv("ALERT_DESTINATION", "console")
    
    destination = destination.lower()
    
    msg_body = (
        f"Vulnerability Detected:\n"
        f"Project: {project['name']}\n"
        f"Owner: {project.get('owner_name', 'Unassigned')}\n"
        f"Dependency: {dependency['name']}@{dependency['version']}\n"
        f"Vuln ID: {vulnerability['vuln_id']}\n"
        f"Summary: {vulnerability['summary']}\n"
        f"Severity: {vulnerability['severity']}"
    )

    if "console" in destination:
        logger.warning("--- SECURITY ALERT ---")
        logger.warning(msg_body)
        logger.warning("----------------------\n")

    if "email" in destination and os.getenv("SMTP_HOST"):
        try:
            msg = EmailMessage()
            msg.set_content(msg_body)
            msg['Subject'] = f"Security Alert: Vulnerability in {dependency['name']}"
            msg['From'] = os.getenv("EMAIL_FROM", "monitor@example.com")
            
            target_email = project.get("owner_email") or os.getenv("EMAIL_TO")
            msg['To'] = target_email

            if not target_email:
                logger.warning(f"Email alert skipped - no email configured for {project['name']}")
                return

            smtp_host = os.getenv("SMTP_HOST")
            smtp_port = int(os.getenv("SMTP_PORT", "587"))
            smtp_secure = os.getenv("SMTP_SECURE", "false").lower() == "true"
            
            # Simple SMTP login wrapper
            if smtp_secure:
                server = smtplib.SMTP_SSL(smtp_host, smtp_port)
            else:
                server = smtplib.SMTP(smtp_host, smtp_port)
                server.starttls()
                
            server.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"))
            server.send_message(msg)
            server.quit()
            logger.info(f"Email alert sent for {vulnerability['vuln_id']}")
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")

    if "webhook" in destination:
        try:
            from src.db import get_engine
            from sqlalchemy import text
            import json
            
            engine = get_engine()
            with engine.connect() as conn:
                webhook_url = conn.execute(text("SELECT setting_value FROM system_settings WHERE setting_key = 'webhook_url'")).scalar()
                headers_raw = conn.execute(text("SELECT setting_value FROM system_settings WHERE setting_key = 'webhook_headers'")).scalar()
                
            if not webhook_url:
                logger.warning("Webhook alert skipped - no webhook_url configured")
                return
                
            headers = {'Content-Type': 'application/json'}
            if headers_raw:
                try:
                    custom_headers = json.loads(headers_raw)
                    headers.update(custom_headers)
                except ValueError:
                    logger.error("Failed to parse webhook_headers JSON. Using default.")

            payload = {
                "project": project['name'],
                "owner": project.get('owner_name', 'Unassigned'),
                "dependency": f"{dependency['name']}@{dependency['version']}",
                "vulnerability_id": vulnerability['vuln_id'],
                "summary": vulnerability['summary'],
                "severity": vulnerability['severity'],
                "message": msg_body
            }
            
            requests.post(webhook_url, json=payload, headers=headers, timeout=10)
            logger.info(f"Webhook triggered for {vulnerability['vuln_id']}")
        except Exception as e:
            logger.error(f"Failed to post to webhook: {e}")
