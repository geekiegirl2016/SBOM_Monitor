# Enterprise Authentication Setup

The Supply Chain Monitoring Application supports three authentication methodologies out-of-the-box leveraging RBAC (Role-Based Access Control).

- **Local Authentication** (Default)
- **SAML 2.0 / AD Authentication**
- **DoD CAC / SmartCard PKI Mutual TLS**

## 1. Local Authentication

Enabled by default. Upon initial startup, an administrator account is automatically generated:
- **Username**: `admin`
- **Password**: `admin_changeme`

*Make sure to change the default password immediately via the API or directly via DB hashing.*
To disable Local Auth across the entire UI frontend (useful in high-security DoD deployments), define in your `.env` or Docker env block:
```bash
LOCAL_AUTH_ENABLED=false
```

## 2. SAML 2.0 / Active Directory Integration

SAML functionality requires mounting XML metadata or configuring IDP URLs directly into the application layer. The application expects python's `python3-saml` module for native hooks.

### Environment Variable Bindings
To activate SAML SSO routing, you must define the IDP endpoints:
```bash
SAML_ENABLED=true
SAML_IDP_SSO_URL=https://your-idp.example.com/sso/saml
SAML_IDP_CERT="..."
SAML_SP_ENTITY_ID=supply-chain-monitor-sp
```
Developers: The backend enforces `/api/saml/sso` to generate the AuthNRequest, and consumes assertions at `/api/saml/acs`. You must define your claim mapping (e.g. mapping AD Security Groups to `admin` or `viewer`).

## 3. CAC Support (Smart Card PKI Mutual TLS)

CAC authentication is natively supported via Header Parsing (`X-Forwarded-Client-Cert` / `X-SSL-Cert`). 
The Flask backend expects a reverse-proxy (NGINX) to terminate the SSL MTLS tunnel, validate the DoD Root CA, and pass the stripped certificate down.

### Setting Up NGINX Reverse Proxy
To enable CAC support, deploy the container behind an NGINX server with the following VirtualHost structure:

```nginx
server {
    listen 443 ssl;
    server_name monitor.example.mil;

    # Host SSL Certificates
    ssl_certificate /etc/nginx/ssl/server.crt;
    ssl_certificate_key /etc/nginx/ssl/server.key;

    # DoD Root / Intermediate Verification
    ssl_client_certificate /etc/nginx/ssl/dod_ca_chain.pem;
    ssl_verify_client on; # Enforce MTLS Hard gate
    ssl_verify_depth 2;

    location / {
        proxy_pass http://localhost:8000;
        
        # Pass the extracted Certificate and Verification status down to Flask
        proxy_set_header X-SSL-Client-Verify $ssl_client_verify;
        proxy_set_header X-SSL-Client-Cert $ssl_client_cert;
        
        # Standard Headers
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### CAC Parsing Architecture
When the Flask backend sees `X-SSL-Client-Cert` on `/api/cac-login`, it reads the certificate SAN (Subject Alternative Name). If it reads the 10-digit EDIPI mapped to an Administrator or Viewer account in the `users` database table, it immediately issues an authorized session token.
