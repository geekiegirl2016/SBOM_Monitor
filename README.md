# Supply Chain Monitoring Container

A lightweight, containerized vulnerability scanner designed for CI/CD pipelines. This tool exposes an API to ingest SBOMs (Software Bill of Materials) and runs a background cron scheduler to continuously check your project dependencies against the global Google OSV (Open Source Vulnerabilities) API.

## Features
- **API-Driven:** Easily integrate into any CI/CD pipeline.
- **Continuous Monitoring:** Scheduled scans check dependencies for new vulnerabilities every few hours.
- **Aggregated OSV Integration:** Queries OSV, which aggregates CVEs, GitHub Advisories, and native ecosystem databases (NVD, npm, PyPI, Go, Rust, etc.).
- **Pluggable Alerting:** Send vulnerability reports to the Console, an Email address, or create a ServiceNow incident.

---

## 🚀 Getting Started

### 1. Build the Container
Simply build the Docker image from the provided `Dockerfile`.

```bash
docker build -t supply-chain-monitor .
```

### 2. Configure Environment
Copy the example environment configuration:
```bash
cp .env.example .env
```
Edit the `.env` file to configure your desired alerting destinations and cron schedule.

### 3. Run the Container
You can run the container by providing a connected PostgreSQL instance via the `.env` configuration.

```bash
docker run -d \
  -p 8000:8000 \
  --env-file .env \
  --name supply_chain_monitor \
  supply-chain-monitor
```

---

## 💻 How to Use It (CI/CD Pipeline)

Once the container is running and accessible inside your network, pipelines can register their dependencies by POSTing a CycloneDX SBOM JSON file to the `/api/sbom` endpoint.

### Example usage with `curl`:
Assuming your pipeline successfully generates a `sbom.json`:

```bash
curl -X POST http://YOUR_CONTAINER_IP:8000/api/sbom \
  -H "Content-Type: application/json" \
  -d @sbom.json
```

**Optional Query Parameter:**
You can override the project name by passing `?project=MyCustomProject`:
```bash
curl -X POST "http://YOUR_CONTAINER_IP:3000/api/sbom?project=Backend-API" \
  -H "Content-Type: application/json" \
  -d @sbom.json
```

---

## 🛠 Features & Configuration

### Available `ALERT_DESTINATION` settings
In your `.env` file, change `ALERT_DESTINATION` to control where findings go. You can combine them with commas (e.g., `console,email`).
- `console`: Standard out warnings.
- `email`: Configure SMTP variables in `.env` to send emails via Nodemailer.
- `servicenow`: Configure ServiceNow REST API variables in `.env` to auto-create tickets.

### Customizing the Scan Interval
Modify `SCAN_INTERVAL_CRON` in `.env` to adjust scan frequency.
- Every 4 hours: `"0 */4 * * *"`
- Nightly at midnight: `"0 0 * * *"`

Set `SCAN_ON_STARTUP="true"` to trigger a scan immediately when the container spins up.
