# AgencyFlow V2 — private operator release add-on

This changes only the existing FastAPI demo router and HTML. It does not replace your working n8n workflows or CRM. It adds PostgreSQL-backed intake history, review state, stable retry keys, a server-side approval token, atomic approval claiming and explicit uncertain execution states. This is a private demo, not a public multi-tenant production service.

## 1. Before installing (Windows PowerShell)

Run from the existing AgencyFlow Docker project root.
- Finish or reject any V1 approvals still pending. V1 browser-only approval state is not migrated.
- Save the existing two files: `Copy-Item backend/demo_routes.py backend/demo_routes.v1.bak` and `Copy-Item backend/demo.html backend/demo.v1.bak`.
- Save your existing Compose file and backend/requirements.txt locally. Do NOT upload .env, credentials, database backups or production data.
- Export your 4 AgencyFlow workflows individually from n8n's editor menu (Download/Export JSON), save privately; review for inline secrets.
- Check `docker compose ps` and `docker compose config --quiet`.
- Confirm original intake webhook path /webhook/client-inquiry and the n8n response keys status=pending_approval, approval_url, draft_response, classification, sources, validation_issues.
- Confirm Wait uses POST, X-Approval-Key auth, 30-minute maximum wait, and replies when the last node finishes with first entry JSON. V2 intentionally limits operator review to 25 minutes.
- The approval branch should return status=completed, human_approved=true, crm_updated=true, lead_id, task_id, plus email test result. Rejection returns status=not_approved or rejected. The final response must be real completion, not an immediate acknowledgement.

## 2. Add the application database

From project root, extract the ZIP to a directory called agencyflow-v2 (this README, schema.sql, demo_routes.py, demo.html). Ensure `postgres` is the actual service name (see docker compose ps).

```powershell
docker compose exec postgres printenv POSTGRES_USER
docker compose cp .\agencyflow-v2\schema.sql postgres:/tmp/agencyflow-schema.sql
```

Run the next command with the actual Postgres administrator username:
```powershell
docker compose exec postgres psql -U YOUR_POSTGRES_ADMIN -d postgres
```
In psql (not PowerShell):
```sql
CREATE ROLE agencyflow_app LOGIN;
\password agencyflow_app
CREATE DATABASE agencyflow_app OWNER agencyflow_app;
\connect agencyflow_app
SET ROLE agencyflow_app;
\i /tmp/agencyflow-schema.sql
\dt
\q
```
Use a new long random password (hex is convenient); keep a local password-manager copy. If the role/database already exists, do not drop it: verify owner and run only the schema against that database. Use the same password in .env below.

## 3. Install the add-on

```powershell
Copy-Item .\agencyflow-v2\demo_routes.py .\backend\demo_routes.py -Force
Copy-Item .\agencyflow-v2\demo.html .\backend\demo.html -Force
Add-Content .\backend\requirements.txt 'psycopg[binary]>=3.2,<4'
```
Keep the existing main.py import and app.include_router(demo_router). Keep the Dockerfile COPY for demo_routes.py and demo.html (and its requirements install). Don't append another router.

Add this variable to the EXISTING .env (do not replace it):
```dotenv
APP_DB_PASSWORD=YOUR_NEW_PASSWORD
```
Add these entries under your EXISTING backend service's environment mapping in Compose (do not duplicate services or replace existing env values):
```yaml
      APP_DB_HOST: postgres
      APP_DB_PORT: "5432"
      APP_DB_NAME: agencyflow_app
      APP_DB_USER: agencyflow_app
      APP_DB_PASSWORD: ${APP_DB_PASSWORD:?Set APP_DB_PASSWORD}
```
If your current environment is a list, use list syntax instead (e.g. - APP_DB_HOST=postgres). Preserve DEMO_UI_KEY, N8N_INTAKE_KEY, N8N_APPROVAL_KEY, internal validation credentials, N8N_ENCRYPTION_KEY and every other existing setting.

```powershell
docker compose config --quiet
docker compose up -d --build backend
docker compose ps
docker compose logs --tail 80 backend
```
Open http://localhost:8000/demo. Enter existing DEMO_UI_KEY, Load queue. It should show an empty queue initially. Submit a new synthetic inquiry, refresh/reopen dashboard and load queue; review survives. Approve, check n8n, CRM, Mailpit, and queue. Reject a second synthetic inquiry and confirm no new CRM task/email. Do not repeatedly press approve or blindly retry if a result is uncertain.

Check database with:
```powershell
docker compose exec postgres psql -U YOUR_POSTGRES_ADMIN -d agencyflow_app -c "SELECT inquiry_id,status,decision,created_at FROM inquiries ORDER BY created_at DESC;"
```

## State and retry rules

- analyzing: saved in DB before calling n8n.
- pending_approval: review draft and validated resume path saved in DB. Review expires locally after 25 min; the n8n Wait should have a 30 min timeout.
- executing: exactly one request can claim a pending row via conditional SQL UPDATE. Calls n8n once; browser never gets the approval URL.
- completed/rejected: accepted expected final n8n response. Inspect result for email sandbox status.
- expired: local review window elapsed. Check n8n Wait timeout branch; no execution via V2.
- needs_reconciliation: uncertain response or contract failure. Inspect n8n execution, CRM and Mailpit; do not retry automatically.
- If backend crashes in analyzing/executing, inspect results manually. State is not reset just because the backend restarts.
- Retry key reuses the same inquiry for the same submission, not all inquiries by the same email. CRM 409 handling must stay in workflow. Exactly-once across CRM + email is not guaranteed; safe per-action idempotency/outbox is a future extension.

## 4. MCP integration: two approaches

Existing MCP Client Tool can read CRM information through the MCP Server Trigger. Keep that endpoint private, authenticated and restricted to read operations. Never expose a CRM lookup-by-email tool publicly.

Optional isolated MCP demo (safe synthetic/public catalog; no CRM records):
1. Create a new workflow `AgencyFlow - Demo Service Catalog` with an Execute Sub-workflow Trigger (no required inputs) connected to Edit Fields/Code that emits only explicitly approved public-safe catalog information already present in your synthetic knowledge docs.
2. Create `AgencyFlow - Catalog MCP`: MCP Server Trigger path agencyflow-catalog; choose Bearer Auth and create a dedicated random token, never reuse CRM or approval secrets. Connect Call n8n Workflow Tool, name it get_service_catalog, description "Read the demo agency's public-safe service catalog; no customer information or side effects", choose the catalog workflow. Publish both if required by the editor.
3. Test on local n8n using a separate Manual Trigger -> AI Agent + chat model + MCP Client Tool, streamable HTTP, production URL from MCP Server Trigger (replace localhost:5680 by n8n:5678 inside Docker), same Bearer credential. Ask which service the demo company provides. Verify actual tool call. No write tools.
4. Newer n8n versions have Instance settings > Instance-level MCP. This is separate from a tool-specific MCP Server Trigger. If using it, expose only the public-safe demo workflow; do not expose Client Intake, workflow editing or business write tools broadly. Use only authorized and scoped clients; disable after testing if unused.
5. Claude can add remote MCP connectors on supported plans. When a company provides a reachable secure HTTPS MCP endpoint and compatible auth, use Claude Settings > Connectors > Add custom connector, then test get_service_catalog. ChatGPT custom MCP requires eligible Business/Enterprise/Edu workspace and admin permissions as of current official docs; do not assume Plus supports it. For a private endpoint use an approved secure MCP tunnel if supported, or an authenticated HTTPS route controlled by the client. A cloud AI cannot reach localhost. Do not expose this stack to the internet just for a demo.
6. If you have no eligible account/host, the internal n8n MCP client is the actual local demo; external assistant integration is a handover-ready design, not a tested integration.

## 5. Client delivery (safe, private deployment)

Recommended: client-owned Linux server or private company network. For a first delivery keep operator dashboard, editor, CRM, Qdrant, Postgres and Mailpit on loopback/private networks; use SSH port forwarding or client VPN. Do not publish them to the world. Mailpit is test-only. No public anonymous intake in this release.

Provision Ubuntu server, Docker Engine + Compose plugin using official Docker instructions. As authorized user, create an empty project directory and transfer sanitized source/config/workflow exports only (e.g. Git private repo or scp). No demo volumes or real data. Your true compose file is needed to verify this deploy; this add-on does not include a duplicate compose file.

- Review compose for pinned versions, loopback bindings, restart policies, named volumes, network names, persistent database storage and container health checks.
- Configure new client-owned secrets in .env, file permission 600 on Linux. Set a fresh n8n encryption key on a NEW instance; preserve it for all future restores. Do not modify the old instance's key. Prepare DB roles and schema on destination. Postgres init scripts run only on new data volumes; run a migration manually for existing volumes.
- Run docker compose config --quiet, docker compose up -d, then docker compose ps/logs. Build backend from source where needed. Configure n8n owner and EspoCRM administrator on destination; choose real sales assignee. Recreate restricted CRM API user/key, internal auth keys, LLM provider billing/API key, embeddings credentials, MCP credential, and SMTP sandbox credential in appropriate n8n credentials. Rebind nodes and workflow IDs/references after import. Re-ingest approved service/pricing docs with matching embeddings and Qdrant collection. Publish required workflows, verify tool calls. Export/import work includes dependencies.
- Use company-owned API accounts, not developer's personal accounts. Verify client owns backups, passwords, domain/VPS and CRM; agree costs, access, support, retention, rollback, and acceptance criteria. Revoke developer access after transition if no longer needed.
- For private remote demo from Windows (host ports must be confirmed):
```powershell
ssh -N -L 8000:127.0.0.1:8000 -L 5680:127.0.0.1:5680 -L 8080:127.0.0.1:8080 -L 8025:127.0.0.1:8025 USER@SERVER
```
Open the same localhost URLs. Keep the tunnel running. This avoids exposing internal services. If local ports occupied, stop the existing local stack with docker compose stop OR choose different local forwarded ports (UI footer links then need adjustment). Avoid docker compose down -v.
- A domain/HTTPS reverse proxy is necessary for authorized public integrations; scope the route to exactly the intended API/MCP endpoints, add authentication/rate limiting, set n8n WEBHOOK_URL and N8N_PROXY_HOPS appropriately for the actual proxy path, review CORS and DNS/TLS. Do not proxy the editor/Mailpit/DB publicly. Do not assume the private review UI is internet-ready.
- Production mail: after approval of sender/domain, configure company SMTP or service API, verify sender, SPF/DKIM/DMARC and consent policies. Swap Mailpit only when client approves real outbound messages; track provider acceptance and delivery/bounce separately. Do not claim email_sent from Mailpit.

## 6. Handover acceptance and limits
Confirm each workflow works after restart, no writes before approval, valid/invalid/unsupported/clarification inquiry branches, repeated click and repeat-submission behavior, duplicate CRM lead handling, reject/no-write, Mailpit capture, restart and reload review history. Review errors in n8n execution history. Test recovery on a separate instance from backups. Use a documented runbook and authorized backups. Existing demo data is synthetic only.

Seven fake-DB/fake-n8n gateway tests pass in the build environment (`python test_gateway.py`, requires fastapi, pydantic and httpx). No live PostgreSQL, Docker, CRM, n8n, external MCP account, or VPS was available for those tests. Real deployment and full integration testing require your existing stack. The dashboard is shared-key private demo auth; production multi-user RBAC/SSO, per-user reviewer identity/audit, encryption/retention policy, observability, queue workers, retries/outbox and load testing remain enhancements.
