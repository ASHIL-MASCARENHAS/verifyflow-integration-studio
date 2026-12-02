# VerifyFlow Integration Studio

An enterprise identity-verification integration simulator built as a Solutions Architect portfolio project. It demonstrates end-to-end onboarding architecture: asynchronous decisioning, client-scoped idempotency, HMAC-SHA256 signed webhooks, exponential-backoff retries, dead-letter triage, and an interactive integration console.

> **Portfolio Integrity Statement:** VerifyFlow Integration Studio is **not affiliated with, connected to, or modeled on HyperVerge or any real KYC vendor**. All verification decisions are produced by a deterministic rules simulator using **synthetic metadata only**. Never submit real government IDs, Aadhaar/PAN numbers, biometrics, or PII.

---

## Architecture Overview

```mermaid
flowchart LR
  Partner["Partner App / API Playground"] -->|"X-API-Key + Idempotency-Key"| API["FastAPI v1 API (:8000)"]
  API -->|"202 Accepted"| Partner
  API -->|"SQLAlchemy 2.x + Alembic"| DB[("PostgreSQL 16 / SQLite")]
  API -->|"Async Decision Simulator"| Sim["Deterministic Rules Engine\n(low / medium / high)"]
  Sim -->|"HTTPX + HMAC-SHA256"| Rcv["Demo Webhook Receiver (:8001)"]
  Worker["Async RetryScheduler"] -->|"Exponential Backoff / DLQ"| DB
  UI["React + TS Console (:5173)"] -->|"Explorer, Retries, Metrics"| API
```

Read more in:
- [Solution Brief](docs/SOLUTION_BRIEF.md)
- [Architecture & Sequence Diagrams](docs/ARCHITECTURE.md)
- [Architecture Decision Records](docs/DECISIONS.md)
- [Partner Integration Guide](docs/INTEGRATION_GUIDE.md)
- [3-Minute Interview Demo Script](docs/DEMO_SCRIPT.md)

---

## Quick Start (Docker Compose — One Command)

```bash
# macOS / Linux
cp .env.example .env
docker compose up --build
```

```powershell
# Windows PowerShell
Copy-Item .env.example .env
docker compose up --build
```

Services started:
- **Integration Console (Frontend):** `http://localhost:5173`
- **VerifyFlow API & OpenAPI Docs:** `http://localhost:8000/docs`
- **Demo Webhook Receiver:** `http://localhost:8001/docs`
- **PostgreSQL 16:** `localhost:5432`

---

## Local Development Setup (Windows PowerShell, Without Docker)

### 1. Backend API (`http://localhost:8000`)
From the repository root:
```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run Alembic migrations (SQLite default from .env) and start the API
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 2. Local Demo Webhook Receiver (`http://localhost:8001`)
In a second PowerShell terminal from the repository root:
```powershell
.\.venv\Scripts\python.exe -m uvicorn webhook_receiver.app:app --reload --port 8001
```

### 3. Frontend Integration Console (`http://localhost:5173`)
In a third PowerShell terminal from the repository root:
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Pre-seeded synthetic verification requests and webhook deliveries load automatically (`SEED_DEMO_DATA=true`).

---

## Running Tests & Migrations

From the repository root in PowerShell:

### Alembic Migration (SQLite Fallback)
```powershell
$env:DATABASE_URL = "sqlite:///./verifyflow_migration_check.db"
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
cd ..
Remove-Item backend\verifyflow_migration_check.db
Remove-Item Env:\DATABASE_URL
```

### Backend Tests (`pytest`)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
Covers:
- API key authentication (`missing`, `invalid`, `inactive` -> `401`)
- Synthetic-only validation guards (rejecting Aadhaar/PAN/email patterns and sensitive metadata keys -> `422`)
- Client-scoped idempotency (`X-Idempotent-Replay: true` and `409 IDEMPOTENCY_CONFLICT`)
- Simulated low/medium/high decision paths and audit event timelines
- HMAC-SHA256 timestamped signing, replay tolerance, and signature verification endpoint
- HTTPX error classification (`http_5xx`, `timeout`, `http_4xx`), exponential backoff scheduling, dead-letter transitions, and manual retry recovery
- Local demo webhook receiver signature verification and flaky simulation mode

### Frontend Tests & Build (`vitest` + `tsc` + `vite`)
```powershell
cd frontend
npm test
npm run build
```

---

## 3-Minute Demo Highlights

Follow [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) to demonstrate:
1. **Overview Console:** Live onboarding milestones, KPIs, simulated decision distribution, and incident queue.
2. **API Playground:** Submit a verification (`202 Accepted`), replay with identical `Idempotency-Key` (`X-Idempotent-Replay: true`), mutate payload to trigger `409 Conflict`, and inspect the audit timeline in **Verification Explorer**.
3. **Failure & Recovery:** Toggle the local webhook receiver to `503 Outage` or `Flaky (2x 502)`, observe exponential backoff & dead-letter classification in **Webhook Deliveries**, switch receiver back to `Healthy`, click **Manual Retry**, and verify the `HMAC-SHA256` signature.

---

## Screenshots

### Integration Overview
![VerifyFlow integration overview dashboard](assets/screenshots/overview_dashboard.png)

### Verification Explorer
![Verification explorer with event timeline](assets/screenshots/verification_explorer.png)

### API Playground
![Successful API Playground verification request](assets/screenshots/API_Playground_successfull_request.png)

### Idempotency Conflict Handling
![Idempotency conflict response](assets/screenshots/Idempotency_Replay.png)

### Webhook Failure and Manual Recovery
![Webhook retry and manual recovery](assets/screenshots/Webhook_retry_view.png)

---

## Known Limitations

- **Synthetic Simulator Only:** VerifyFlow Integration Studio is a synthetic integration simulator, **not** a production KYC or identity-verification platform. Decisions (`approved`, `manual_review`, `rejected`) are generated deterministically from `simulated_risk`; no ML/AI fraud models, OCR, biometric liveness, or government registry checks are implemented.
- **No Real PII Permitted:** Requests with Aadhaar/PAN-shaped references, email addresses, or sensitive metadata keys are rejected (`422`), and no document images or real identity attributes are accepted.
- **Single-Node Local Execution:** Async processing runs in-process via FastAPI `BackgroundTasks` and a single-node `RetryScheduler`, and `webhook_receiver` stores its recent event history in memory. Production deployments require a distributed broker (e.g., Celery/Redis or SQS), dedicated worker replicas, and SSRF egress filtering on `webhook_url`.
- **Docker Verification:** `docker-compose.yml` and service Dockerfiles are included, but Docker execution could not be verified on the local Windows build host where Docker is not installed.

---

## What Changes in Production

| Area | Local / Sandbox Implementation | Production Architecture |
|---|---|---|
| Secrets Management | `.env` sandbox values | AWS/GCP Secrets Manager + KMS rotation |
| Async Worker & Queue | FastAPI `BackgroundTasks` + DB `RetryScheduler` | Celery + Redis or AWS SQS + dedicated worker autoscaling + DLQ |
| Database & Backups | Single Postgres container / local SQLite | Managed PostgreSQL with Multi-AZ failover & PITR backups |
| Security & Rate Limits | API key SHA-256 lookup + schema guards | Per-client Redis rate limiting, OIDC/SSO RBAC for operators, SSRF IP filtering on `webhook_url` |
| Observability | Structured JSON stdout logs + `X-Correlation-ID` | OpenTelemetry traces, Prometheus metrics, PagerDuty alerts on DLQ growth |
| Retention & Compliance | Synthetic metadata only | Formal DPIA, encrypted document vault with short TTLs, SOC 2 / ISO 27001 audit controls |
