# SBOM Supply Chain Monitor 🛡️

The **SBOM Supply Chain Monitor** is an Enterprise-grade, Zero-Trust compliance platform engineered to track, analyze, and alert on application dependencies and software vulnerabilities precisely mapping against Department of Defense (DoD), specific Iron Bank architectural constraints, and DevSecOps best practices.

![Application Architecture](https://img.shields.io/badge/Architecture-Python_Flask_%7C_Vue.js-blue)
![Security Standard](https://img.shields.io/badge/Architecture-Zero--Trust_Ready-success)

---

## 🔥 Key Enterprise Features

### 1. Dual-Ingestion SBOM Tracking
The platform supports asynchronous pipeline payload evaluations through standard endpoints, while actively defending against malicious API requests with internal Polling.
- **CI/CD Push Mechanism:** Downstream runners (GitLab, GitHub Actions) can rapidly `POST` dynamically generated CycloneDX/SPDX dependencies direct to the `/api/sbom` endpoint payload.
- **Harbor Native Sync (Air-Gapped):** To aggressively cut out compromised CI/CD pipelines entirely from the trust chain, the monitor natively queries out to Harbor Registries autonomously every 15 minutes to forcefully rip Registry-verified Sandbox SBOMs straight from the Vaults.

### 2. Live OSV Vulnerability Scanning
All ingested components are automatically run against the **Open Source Vulnerability (OSV)** live database via natively executing `APScheduler` cron scripts mapping component architectures directly into specific CVE triggers.

### 3. Integrated Webhook Alerting
Completely agnostic `requests.post()` webhooks allow the platform to instantly broadcast targeted, high-urgency notifications to ServiceNow, Splunk, Jira, Slack, or any compatible REST API when catastrophic `HIGH` or `CRITICAL` dependencies manifest in the production ledger.

### 4. Advanced Centralized Control Panel
Administrators interact via a premium, dark-mode GUI engineered in Vue3 to execute:
- **Identity Orchestration:** Dynamically configure Viewer vs Admin roles, explicitly toggling Multi-SSO vectors natively.
- **Dynamic Banners:** Rapidly assign Classification tags (e.g. `UNCLASSIFIED` vs `CUI`) utilizing visual styling tools impacting all users simultaneously across the network via backend system tables.
- **Pipeline Overrides:** Admins globally manage all project artifacts internally, deleting failed/obsolete pipelines with one click.

### 5. Triple-Threat IAM Deployments
The application supports seamless integrations of:
1. **Local Authentication:** Lightweight SQLite hash configurations using strictly hashed `Bcrypt` vectors.
2. **SAML / SSO Toggles:** Out-of-the-box infrastructure specifically to integrate external OAuth Identity Providers (IDPs).
3. **DoD CAC/PKI Access:** Specifically tailored to consume and authorize specific Extracted `EDIPI` headers passed strictly from a trusted external `Nginx Mutual TLS (MTLS)` Reverse Proxy context.

### 6. A+ Interactive OpenAPI Documentation
Developers benefit from a beautifully generated `OpenAPI 3.0` **Swagger UI** boundary at `/api/docs`. All underlying routing structures strictly enforce JWT `Bearer` token verification, providing absolute Zero-Trust endpoints. 

---

## 🛠 Deployment & Bootstrapping

### 1. Requirements
- Docker Desktop
- Python 3.10+ (if deploying bare-metal)

### 2. Standup Procedure
A standard native execution is completely wrapped in Docker allowing immediate localized deployment:

```bash
# 1. Build the Application Container
docker build -t supply-chain-monitor .

# 2. Deploy Container Mapping Local Port 8000 and the Database Payload
docker run -d -p 8000:8000 -v "$(pwd)/data:/app/data" --name supply_chain_monitor supply-chain-monitor
```

### 3. Initial Configuration
Upon initial `init_db()` boot, the application securely seeds a baseline `system_settings` table to prevent external `--env` reliance and configures the default global administrator account:
- **URL**: `http://localhost:8000`
- **Username**: `admin`
- **Password**: `admin_changeme`

You are heavily encouraged to log strictly into the **⚡ Admin Console**, execute password rotations, and actively deploy your Custom Security Banners prior to deploying into a widespread production landscape!

---

*This operational DevSecOps infrastructure strictly supports the hardening mission directives surrounding Software Bill of Materials tracking across Zero-Trust networking zones.*
