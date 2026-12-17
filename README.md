# Sauti

Sauti is an AI assistant that plugs into business portals as a side panel. Users type or speak in Kiswahili, English or a
mix. Sauti understands the request, hands it to a Finance, Procurement or HR specialist, reads **Business Central (BC)**
through permission-checked tools, and asks a human to approve anything that would change data. It also runs daily jobs
that prepare repetitive work for approval.

## Architecture

```mermaid
flowchart LR
  U[User: types or speaks] --> P[Portal page<br/>Green Com or Haki]
  P -- "1. signed token (10 min)" --> L[loader.js + iframe panel]
  L -- "REST + WebSocket" --> S[Sauti<br/>Django, Channels, Postgres]
  S -- "verify token<br/>identity + role" --> S
  S -- "audio" --> STT[STT service<br/>faster-whisper]
  S -- "understand + agent loop" --> O[Ollama<br/>qwen3.5:9b]
  S -- "tools (read) / approved writes" --> BC[(Business Central<br/>on this laptop)]
  subgraph VM["Azure VM 'sauti-ai' (Tailscale only, no public ports)"]
    STT
    O
  end
```

```
 user text/voice -> panel -> Sauti: verify token -> (voice) STT -> understanding -> router (role check)
   -> specialist agent (max 6 steps) -> tools (permission check + audit on EVERY call) -> BC
   -> reply in the chosen language + tables
   -> any write = PendingAction -> human Confirm/Cancel (or yes/no words matched in code) -> only then created in BC
```

| Path | What |
|---|---|
| `packages/bc/` | Shared Business Central connector (`pip install -e packages/bc`): paging, cache, timeouts, safe OData quoting |
| `backend/` | Django project: `core` (portals, permissions, tokens), `llm`, `nlu`, `tools`, `agents`, `approvals`, `audit`, `scheduler`, `speech`, `widget`, `evals` |
| `panel/` | React panel (Vite). Builds into `backend/widget_dist/panel`, served at `/widget/panel/` |
| `stt/` | Speech-to-text service that runs on the VM |
| `hosts/haki-portal/` | A second, made-up host page ("Haki Client Services Portal") with its own login and token endpoint |
| `scripts/` | `start_sauti.ps1`, `stop_sauti.ps1`, `ai_server.ps1`, `create_ai_vm.ps1`, `deploy_stt.ps1` |
| `docs/portal_integration.md` | The exact small changes for the Green Com portal |

## Setup (one-off)
1. **Business Central** running (BC280), the *Green Com Sauti Connector* AL extension published, Kenyan demo data seeded.
2. **Python 3.11 + Docker + Node** on this laptop. `cd backend; python -m venv .venv; .\.venv\Scripts\pip install -e ..\packages\bc -r requirements.txt` (or see `pip freeze` in `.venv`).
3. **`backend/.env`** from `.env.example` (DB password, `BC_BASE_URL`, `BC_COMPANY_NAME`, `BC_LOCAL_CURRENCY`, `OLLAMA_BASE_URL`, `STT_BASE_URL`). `.env` files are git-ignored.
4. **AI server:** `az login`, then `.\scripts\create_ai_vm.ps1` (needs a Tailscale auth key in `$env:TAILSCALE_AUTHKEY`). It creates `sauti-ai` with no inbound ports. Pull the models on the VM: `ollama pull qwen3.5:9b`.
5. **Speech (optional):** `.\scripts\deploy_stt.ps1`, then `STT_BASE_URL=http://sauti-ai:8001` in `backend/.env`.
6. **Panel:** `cd panel; npm install; npm run build`.

## Run it
```powershell
.\scripts\start_sauti.ps1          # VM, Tailscale check, Postgres, migrate, seed, Sauti :8765, Haki portal :5174
.\scripts\stop_sauti.ps1           # stops everything AND deallocates the VM (saves credits)
```
**Green Com portal:** apply the four edits in [docs/portal_integration.md](docs/portal_integration.md), then run the portal
backend (`:8010`) and frontend (`:5173`). Open the portal, sign in, click the **S** button.
**Haki portal:** http://localhost:5174 (demo logins are printed once into `hosts/haki-portal/users.local.json`).

Developer commands (from `backend/`, using `.\.venv\Scripts\python`):
`manage.py check_models` · `sauti_chat --role ACCOUNTANT --user brian --employee E0020 --text "..."` ·
`run_jobs` (the daily jobs, by hand) · `setup_schedules` + `qcluster` (real schedules) · `eval_models` · `eval_stt` ·
`purge_audit --days 365` · `pytest` (139 tests, no BC or VM needed).

## What each user can do
Identity, role and BC employee number come **only** from the portal's signed token. The permission matrix (per portal, editable
in the admin) is: Finance manager: Finance (reads; writes need approval) + Procurement reads. Accountant: Finance. Procurement
officer: Procurement. HR manager: HR. Employee: their own HR records only. Admin: all, configurable.

## Models, evaluation and licences
| Role | Model | Licence |
|---|---|---|
| Understanding + agent | **Qwen3.5 9B** (`qwen3.5:9b`, Alibaba Qwen) | Apache 2.0 |
| Understanding (tested) | AfriqueQwen3.5-4B-50Langs-Instruct (McGill-NLP), GGUF by mradermacher | **CC BY 4.0** |
| Speech, Swahili | msingiai/sauti-asr (fine-tune of Whisper large-v3-turbo / Paza), converted to CTranslate2 | check the model card before redistribution |
| Speech, English/mixed | Whisper large-v3-turbo via faster-whisper | MIT |
| Baselines (not run) | Gemma 4 E4B, Jacaranda UlizaLlama | check each model card |

**Evaluation (2026-12-09, a first sample of 24 cases per model on the CPU-only VM; the full 134-case set is in `backend/apps/evals`):**

| Understanding model | Intent | Module | Entities | Invalid JSON | Latency |
|---|---|---|---|---|---|
| qwen3.5:9b | **92%** | 100% | 92% | 0% | 57 s |
| AfriqueQwen3.5 4B | 58% | 75% | 58% | 4% | 15 s |

Decision: **qwen3.5:9b for both roles** (one model, simpler). Caveats: small sample; Swahili replies from the 9B model are
understandable but sometimes clumsy; the VM has no GPU, so each model call takes ~1 minute. A GPU VM or a shorter prompt is the
next speed-up. Re-run any time: `manage.py eval_models --role understanding --models qwen3.5:9b --limit 6`.

### Attribution (CC BY 4.0)
Sauti includes **AfriqueQwen3.5-4B-50Langs-Instruct** by **McGill-NLP**
(https://huggingface.co/McGill-NLP/AfriqueQwen3.5-4B-50Langs), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the GGUF quantisation is by **mradermacher**
(https://huggingface.co/mradermacher/AfriqueQwen3.5-4B-50Langs-Instruct-v1-i1-GGUF). Changes: quantisation only.
The same notice is in the panel's **About** section.

## Security design
- **Identity:** HS256 token signed by the portal with a per-portal secret; Sauti rejects expired, tampered, wrong-algorithm,
  unknown-portal, unknown-role and long-lived tokens. Nothing the user types (in any language) can change role or employee number;
  model-supplied arguments like `employee_no` or `requestedBy` are dropped and replaced from the token.
- **Permissions in the backend:** every tool call passes one gate (permission check, then run, then audit). The model only *sees*
  tools its role may use, and a call to a hidden tool is refused.
- **Human in the loop:** write tools only create a `PendingAction`. Confirm/Cancel buttons or typed/spoken words matched **in code**
  (yes/ndio/sawa... vs no/hapana/acha...; "no" always wins; unclear asks again); chat actions expire after 5 minutes; both
  decisions are logged. Sauti creates requests/drafts only: posting and payments stay in BC workflows.
- **Numbers:** a reply containing a number no tool returned is replaced by the tool's own summary.
- **Network:** BC, Ollama and STT are never exposed to the internet. The VM has no inbound ports (Azure firewall + `ufw`, Tailscale only).
- **Browser:** the panel only runs in pages listed in the portal's allowed origins (CSP `frame-ancestors`, CORS, WebSocket Origin check,
  and the host origin is verified at session start). Per-user rate limit.
- **Audit:** append-only, with phone numbers, labelled ID numbers and KRA PINs masked before storage.
- **Secrets:** none in the repo; `.env` and generated secrets are git-ignored; `export_portal_secret` never prints a secret.

## Known limits (honest list)
- Each model call takes about a minute on the CPU VM, so demos should use the suggested chips and expect waits.
- The UI was built and compiled but I could not click through it in a browser from this environment; test it once yourself.
- Voice: hands-free mode uses an energy-based voice detector (adaptive pauses, connector-aware), not Silero VAD. Spoken replies use the browser's voices; Kiswahili voice availability depends on the device.
- `leaveRequests` has no "submitted on" date in the AL API; the "waiting more than 2 days" reminder counts from when Sauti first saw the request.
- The value page uses estimated manual minutes per task (editable in the admin) and is an estimate, not a measurement.
- Demo data: no customer payments or opening stock were posted in BC yet, so payment tools return little.

## 3-minute demo script
Start: `.\scripts\start_sauti.ps1`. Open the Green Com portal, sign in as the finance user, click **S**.

**Kiswahili (about 1:30)**
1. Tap the chip *"Nionyeshe wateja ambao hawajalipa"*. Sauti asks once: *"Ungependa nikujibu kwa Kiswahili au English?"* Press **Kiswahili**. Watch the live steps, then the table (amounts right-aligned with GBP).
2. Type *"Nipe ripoti ya madeni ya wateja"* (receivables report): who paid, who has not, how much each owes.
3. Type *"Andaa vikumbusho vya malipo kwa ankara zilizochelewa"*. An approval card appears with the amount and currency. Say or type **"ndio"** (or press Confirm). Show the decision in the admin's audit log.
4. Sign out, sign in as the employee, ask *"Nionyeshe wateja ambao hawajalipa"*: Sauti refuses politely ("Samahani, nafasi yako (EMPLOYEE)...").

**English (about 1:30)**
5. Switch **Reply in** to English. Ask *"Which items are low on stock?"* as the procurement officer, then *"Create a purchase requisition for 20 of 70061"*. Press **Cancel** on the card to show nothing changes in BC; ask again and **Confirm**.
6. Say *"Tuna laptops ngapi stoo?"* (mixed): the same agent answers in the chosen language.
7. Open **Approvals**: the daily jobs (`manage.py run_jobs`) queued draft reminders and low-stock requisitions for the right roles. Approve one.
8. Pluggability: open http://localhost:5174 (Haki Client Services Portal): different colours, its own login, only Finance and HR agents, the same Sauti panel from one script tag.
9. Show `/admin` (audit log, usage) and the hours-saved summary (`/api/v1/value`).
