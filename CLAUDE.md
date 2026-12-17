# SAUTI + GREEN COM BUSINESS PORTAL + BUSINESS CENTRAL

## Who this is for
Intern (AI agent engineering) at Green Com Enterprise Solutions, a Nairobi-based Microsoft Dynamics partner.
Clients use Business Central (BC) for Finance, Procurement and HR; Green Com builds portals that connect to BC
through OData web services and AL extensions. SAUTI is an AI agent module that plugs into those portals so users
can type or speak in Kiswahili, English or a mix, and Sauti does the work against BC, with human approval for any
action. Evaluated around mid-February 2027. The intern is learning: explain decisions briefly, keep code readable.

## The five parts
1. BUSINESS CENTRAL (source of truth), on this laptop
   - BC 28 on-premises, server instance BC280, Windows authentication.
   - Web client http://localhost:8080/BC280/ ; OData/API http://localhost:7048/BC280/ ; developer port 7049.
     SQL Server instance BCDEMO, database "Demo Database BC (28-0)".
   - Company: CRONUS International Ltd. (local currency GBP; never hard-code a currency).
   - Kenyan demo data: customers Twiga Distributors (C00030), Mama Mboga Supplies (C00040), Nairobi Office Mart
     (C00050) and others; vendors KEN-V001..; items KEN-I001..I005; employees KEN-E001..E006 (Amina Wanjiku Finance
     Manager, Brian Kiptoo Accountant, Grace Atieno HR Manager, Daniel Mwangi Procurement Officer, Faith Njeri
     Systems Administrator, Peter Otieno Operations Officer). Mapping files used by scripts/seed_kenya_demo.py.
   - BC must NEVER be exposed to the internet. Only backends on this laptop call it.
2. SHARED BC CONNECTOR (bc/ package)
   - Built from app/bc_connection.py (already working). BCClient with paging, caching, timeouts, safe OData
     escaping, BCUnavailable errors. Used by both the portal and Sauti.
3. AL EXTENSION "Green Com Sauti Connector" (bc-extension/, AL)
   - Custom API pages under api/greencom/sauti/v1.0: customer balances, open customer entries, payments, vendor
     balances, item stock, employees.
   - HR leave (types, balances, requests) and purchase requisitions stored IN BC, with approve/reject actions, and
     permission set "GC SAUTI API" limiting what Sauti can touch.
   - Object range 50100-50149, prefix "GC".
4. GREEN COM BUSINESS PORTAL (portal-backend/ + portal-frontend/), the HOST app
   - Django + DRF + SimpleJWT backend (port 8001), React + Vite frontend (port 5173), Postgres in Docker for portal
     users/roles only.
   - Roles: ADMIN, FINANCE_MANAGER, ACCOUNTANT, PROCUREMENT_OFFICER, HR_MANAGER, EMPLOYEE.
   - Reads BC directly for Finance, Procurement and HR pages. Business Central / Fluent look with our own name
     (no Microsoft, Dynamics or Copilot logos or names).
   - Empty #assistant-slot in its layout where Sauti is embedded, and a token endpoint that signs who the
     logged-in user is.
5. SAUTI (sauti/), the independent AI agent module
   - Django + DRF + Channels (WebSockets), its own Postgres, its own BC access via bc/.
   - Understanding layer: Kiswahili/English/mixed/Sheng input (typed or spoken) -> structured English intent.
   - Router + three specialist agents: FinanceAgent, ProcurementAgent, HRAgent. Each agent = toolset + short
     prompt; tools are permission-checked before every call.
   - Approvals: write actions create a PendingAction and wait for Confirm/Cancel or spoken "ndio/sawa/yes" vs
     "hapana/acha/no" (matched in code; "no" always wins). Sauti only creates drafts or requests; it never posts or
     pays in BC.
   - Audit log, usage tracking and "hours saved" value page.
   - React side panel (loader.js + iframe) that any registered portal embeds with one script tag. Live step
     checklist, tables, confirm cards, language toggle, microphone.

## Where the AI models run (NOT on this laptop)
- Laptop has 16 GB RAM and is busy with BC, SQL Server, Postgres, portal and Sauti, so models run on a private
  Azure VM ("sauti-ai", Azure for Students credits, Ubuntu) running Ollama (later speech-to-text).
- VM has NO public inbound ports; reached only via Tailscale: OLLAMA_BASE_URL=http://sauti-ai:11434
  (later STT_BASE_URL=http://sauti-ai:<port>).
- Never install or run models locally. Never expose Ollama or STT publicly.
- VM auto-shuts down at 23:00 Nairobi; scripts/ai_server.ps1 start|stop|status|logs manages it (stop = az vm deallocate).

## Models (free, Hugging Face / Ollama)
- Understanding: McGill-NLP AfriqueQwen3.5-4B-50Langs-Instruct (CC BY 4.0, attribution required), GGUF Q4_K_M via Ollama.
- Agent / tool calling: qwen3.5:9b (Apache 2.0). Use one model for both roles if evaluation shows it works well.
- Baselines: Gemma 4 E4B, Jacaranda UlizaLlama.
- Speech-to-text: msingiai/sauti-asr (Kenyan Swahili) and Whisper large-v3-turbo (English/mixed), faster-whisper on VM.
- Model choice is made by Sauti's evaluation harness (English, Kiswahili, mixed, Sheng, spoken-style sets), not by
  guessing. Record every model licence.

## Request flow
User types/speaks "Nionyeshe wateja ambao hawajalipa"
-> panel sends it with portal-signed token -> Sauti verifies token (identity and role come ONLY from the token)
-> (voice) audio -> STT on VM -> transcript shown
-> understanding model on VM -> intent {module: FINANCE, intent: unpaid_customers, ...}
-> router checks role may use FinanceAgent -> FinanceAgent calls tools -> bc/ -> BC on this laptop
-> results summarised in the user's language, steps shown live, tables rendered
-> any action becomes a PendingAction awaiting human approval -> everything written to the audit log

## Security rules (always)
- Identity, role and BC numbers never come from user text or LLM output.
- Permissions enforced in backends, not just hidden in the UI.
- No secrets in code or repo; .env files are git-ignored.
- BC, Ollama and STT are never exposed to the internet.
- Sauti creates drafts/requests only; posting and payments stay in BC workflows.
- In production, Sauti uses a dedicated BC service account with the GC SAUTI API permission set instead of the
  developer's Windows login.

## Reply language preference (Sauti feature)
- Per-user preference stored in Sauti: UserPreference(portal, user_ref, reply_language: AUTO|SW|EN, set_at).
  Default AUTO. The portal token's "lang" claim can set the initial default.
- First time a user writes/speaks Kiswahili or mixed and has no saved preference, ask once with buttons, in both
  languages: "Ungependa nikujibu kwa Kiswahili au English? / Would you like replies in Kiswahili or English?"
  -> [Kiswahili] [English] [Match how I write]. Save the choice, continue the original request.
- AUTO = reply in the language of the user's latest message (mixed -> Kiswahili with common English business terms,
  matching the user's style).
- User can change it any time: "Reply in: Auto / Kiswahili / English" toggle in the panel header, or by saying/typing
  it ("nijibu kwa Kiswahili", "jibu kwa Kiingereza", "answer in English", "reply in Swahili"), detected by the
  understanding layer as a SET_REPLY_LANGUAGE intent and confirmed briefly in the new language.
- Agents reason in English internally; only the final reply, clarification questions, approval cards and spoken
  output use the chosen language.
- Never translate names, invoice/document numbers, item codes, amounts or currency codes.
- Text-to-speech voice matches the chosen reply language.
- Eval cases: reply-language correctness for every combination of input sw/en/mixed x preference AUTO/SW/EN.

## Build order and current status
Existing code lives OUTSIDE this folder: Documents\BC-Automation (seed scripts) and Documents\portal demo
(AL extension in src/, Django portal in backend/ with session login and roles hr/finance/inventory/admin,
React frontend). The portal has no JWT token endpoint, no 6-role model and no #assistant-slot yet.
Sauti lives here: packages/bc (shared connector, `pip install -e`), backend/ (Django project "sauti").
1. [done] BC280 running, API/OData reachable, Kenyan master data seeded.
2. [partly] Portal connected to BC (read pages exist in "portal demo"; token endpoint + roles pending).
3. [done] Azure VM sauti-ai (rg sauti-rg, southafricanorth, Standard_B4as_v2 4 vCPU/16 GB CPU-only, Ubuntu 24.04, no inbound
   ports, auto-shutdown 20:00 UTC) on Tailscale; Ollama 0.40 with qwen3.5:9b and afriqueqwen3.5-4b-instruct (alias of
   mradermacher/AfriqueQwen3.5-4B-50Langs-Instruct-v1-i1-GGUF:Q4_K_M; the static GGUF repos fail with an mmproj error).
   scripts/create_ai_vm.ps1 + scripts/ai_server.ps1 written. Student quota: 6 vCPU, D/E-series families = 0.
4. [next] Post demo transactions in BC.
5. [done in "portal demo"] AL extension source written; confirm it is published to BC280.
6. Sauti stages (backend/, 139 unit tests pass; run `.\scripts\start_sauti.ps1`):
   - Steps 2-3 foundation + llm provider [done, verified on the VM]. Decision: qwen3.5:9b for BOTH roles
     (sample eval 2026-12-09: intent 92% vs AfriqueQwen 4B 58%; ~57 s/call on the CPU VM). Full 134-case run + baselines pending.
   - Step 4 evals [done: 138 cases, eval_models, eval_stt]  - Step 5 tools [done: 22 tools]  - Step 6 NLU [done]
   - Step 7 agents [done; verified on real BC: EN receivables, SW receivables, "Tuna laptops ngapi stoo?", EMPLOYEE refused]
   - Step 8 reply language [done + tests]  - Step 9 approvals [done: words in code, 5-min expiry, executors, audit]
   - Step 10 scheduler [done: run_jobs, setup_schedules; real run queued 27 low-stock requisitions]
   - Step 11 audit/value [done: masking, append-only, UsageEvent, ToolValue, /api/v1/value, purge_audit]
   - Step 12 portal connection [done: JWT verify, /session, /message, WebSocket, CORS/CSP/origin, rate limit, 2nd portal Haki;
     smoke-tested with real daphne + Haki server]. Green Com portal edits are in docs/portal_integration.md (NOT applied).
   - Step 13 panel [built (panel/ -> backend/widget_dist); NOT click-tested in a browser]
   - Step 14 voice [STT deployed on VM :8001 (turbo + sauti-asr CT2); English verified (WER 14% on 1 synthetic clip);
     Swahili model loads but is unverified (no Swahili audio); push-to-talk + hands-free built, not tested in a browser]
   - Step 15 tests/README/start-stop scripts [done]
   Real BC data: items 70061-70064, vendors V00010.., employees E0010-E0060, "Twiga Distributors" twice (C00010 with stray tab,
   C00030), invoices not overdue, no opening stock, so payment/overdue tools return little (build step 4).
   - Sauti console [done 2026-12-10, 149 tests]: http://localhost:8765/console/ (superuser only): BC connection
     (saved to git-ignored backend/bc_connection.local.json), add portals, API keys, per-portal integration guide.
     Sauti moved from port 8000 to 8020 (8000 is used by another local project). Green Com portal edits are now applied
     (portal demo frontend/.env.local sets VITE_SAUTI_URL); panel still not click-tested.
   - Voice decision (2026-12-11, chosen by the user): the 🎤 button uses the browser's speech service for live text
     (audio goes to Google/Microsoft); hands-free and non-Chrome browsers still use the VM speech-to-text.
7. Demo rehearsal.

## How to work with the user
- Work in small stages; after each one stop, tell them how to run and test it, and wait.
- Ask before installing anything globally or creating/changing cloud resources.
- If something fails, show the exact command/URL and error.
- Update the "Build order and current status" section of this file when a step is done.
