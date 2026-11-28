# Pauti Mitra backend and frontend: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the prototype into one deployable application: an API with a database, officer login with village scoping and an audit log, gates enforced on the server, an officer PWA, weekly tracking with alerts, WhatsApp on the same server, and a Docker deploy to Render with demo data.

**Architecture:** A modular monolith (ports and adapters).
- `engine/` keeps the pure logic and the public-portal code.
- The new `server/` package holds:
  - configuration,
  - the ports (interfaces) and their adapters (demo, public),
  - a SQLAlchemy Core schema,
  - `CaseService` (the workflow and gates; the only writer of case data),
  - auth,
  - the FastAPI routes,
  - jobs,
  - WhatsApp,
  - the static PWA.

The agent and the PWA both call `CaseService`, so the rules live in one place.

**Tech Stack:**
- Python 3.13 (`.venv313`; Docker `python:3.13-slim`)
- FastAPI + uvicorn
- SQLAlchemy 2 Core (SQLite now, PostgreSQL later through `DATABASE_URL`)
- `cryptography` (Fernet), pytest + httpx (`TestClient`)
- Pillow, sarvamai
- Chromium in Docker (for PDFs)
- Plain HTML/JS/service worker (no build step)

**Spec:** `docs/superpowers/specs/2026-11-28-real-world-architecture-design.md` (phases 1-4 only).

## Global Constraints

- **Phase 5 is out of scope.** Build no government adapters (Kutumba, official Bhoomi/RCCMS, e-Janma, SSO), but keep the ports so they plug in later.
- **Never store** Aadhaar numbers or OTPs. **Phone numbers:** a salted SHA-256 hash for lookup + a Fernet-encrypted column for replies; never in clear, never in file names.
- **The AI never decides heirs or blockers.** Facts reach users as code-written `say_kn` text.
- **Gates in the server:**
  - no family before consent;
  - no confirm before read-back;
  - no papers before confirm;
  - any family change resets the read-back and confirmation.
- **Public portals:** at most 1 request per second per portal (`PORTAL_RATE=1.0`), and each lookup cached 24 h.
- **Retention:** purge a case `RETENTION_DAYS=90` days after it reaches `done`. Tracking runs every `TRACK_INTERVAL_DAYS=7`, only for cases at `visit_done` or later.
- **The Render deploy uses `PAUTI_ADAPTERS=demo` only:** made-up records, no real family data.
- **Secrets** come only from the environment (`.env` locally, the Render dashboard in deploy). Never commit them.
- **Commits:** no Claude attribution and no AI footers (user rule).
- **Existing tests must stay green or be migrated:**
  - `engine/test_heirs.py`, `engine/tracker.py`, `engine/voice.py`, `engine/papers.py` self-checks keep running;
  - `engine/test_agent.py`, `app/test_serve.py`, `app/test_whatsapp.py` move into `tests/` against the new code.

## Review Focus

1. **An officer opens a case from another village** by guessing its id: expect **404**, not the case. Test in Task 6: `test_other_village_case_is_404`.
2. **The family is edited after confirmation:** confirmation resets and papers are refused until a new read-back. Test in Task 4: `test_family_change_resets_confirmation`.
3. **A portal is down mid-case:** the case continues with land marked unchecked, and tracking records `unknown` without changing the stage or sending an alert. Tests in Task 4 (`test_land_portal_down_continues`) and Task 9 (`test_tracking_portal_down_no_stage_change`).
4. **Two family members with the same name:** the API returns **422** with "names must be unique", not 500. Test in Task 6: `test_duplicate_names_422`.
5. **The officer saves the family offline and the sync sends it twice:** it's saved once, because each draft carries an id. Test in Task 6: `test_family_save_idempotent`.
6. **A work-list CSV saved from Excel** (UTF-8 with BOM, Kannada names): imported correctly. Test in Task 6: `test_import_worklist_excel_bom`.

---

### Task 1: Environment, configuration, legacy tests under pytest

**Files:**
- Create: `requirements.txt` (replace), `server/__init__.py`, `server/config.py`, `tests/conftest.py`, `tests/test_legacy_selfchecks.py`
- Modify: `engine/papers.py` (`CHROME` from env), `engine/heirs.py` (add `RULES_VERSION`), `.gitignore` (`.venv313/`, `*.db`)

**Interfaces:**
- Produces:
  - `server.config.Settings` (frozen dataclass):
    - `adapters: str` ("demo" | "public")
    - `database_url: str` (default `sqlite:///pauti.db`)
    - `secret_key: str`
    - `fernet_key: str`
    - `chrome: str`
    - `retention_days: int = 90`
    - `track_interval_days: int = 7`
    - `portal_rate: float = 1.0`
    - `survey_db: str | None`
  - `server.config.load_settings(env: Mapping[str, str] = os.environ) -> Settings`
  - `heirs.RULES_VERSION = "hsa1956-2005+isa1925.v1"`
- `server/__init__.py` puts `engine/` on `sys.path` once, so `import heirs, papers, bhoomi, ...` keep working.
- `papers.CHROME` defaults to the macOS path, overridden by the env var `CHROME`.

- [ ] **Step 1:** Create the venv: `/opt/homebrew/bin/python3.13 -m venv .venv313`. Write `requirements.txt` with `fastapi`, `uvicorn`, `sqlalchemy>=2`, `cryptography`, `httpx`, `pytest`, `pillow`, `sarvamai`, then install: `.venv313/bin/pip install -r requirements.txt`. Expected: installs with no build errors.
- [ ] **Step 2: Write the failing tests.**
  - `tests/test_legacy_selfchecks.py` runs, in a subprocess with `.venv313/bin/python`: `engine/test_heirs.py` (expect 11 lines starting `ok`), `engine/tracker.py`, `engine/voice.py`, `engine/papers.py` (expect exit 0).
  - `test_load_settings_defaults`: `load_settings({"PAUTI_SECRET": "s", "PAUTI_FERNET_KEY": k})` gives `.adapters == "demo"`, `.retention_days == 90`, `.track_interval_days == 7`, `.portal_rate == 1.0`.
  - `test_load_settings_requires_secret`: missing `PAUTI_SECRET` raises `RuntimeError`.
- [ ] **Step 3:** Run `.venv313/bin/pytest tests -q`. Expected: the settings tests FAIL (module missing).
- [ ] **Step 4:** Implement `server/config.py`, `server/__init__.py`, the `papers.CHROME` env override and `heirs.RULES_VERSION`.
- [ ] **Step 5:** Run `.venv313/bin/pytest tests -q`. Expected: all PASS.
- [ ] **Step 6:** Commit: `git commit -m "Server skeleton: settings, legacy self-checks under pytest"`.

### Task 2: Ports and adapters (demo, public)

**Files:**
- Create: `server/ports.py`, `server/adapters/__init__.py`, `server/adapters/demo.py`, `server/adapters/public.py`, `server/adapters/limits.py`, `tests/test_adapters.py`

**Interfaces:**
- Consumes: `Settings` (Task 1).
- Produces (`server/ports.py`, `typing.Protocol` + dataclasses):
  - `Place(village: str, dist: str, taluk: str, hobli: str, vlg: str, lgd: str, place_name: str = "")`
  - `LandResult(found: bool, owners: list[dict], hissa: str | None, need_hissa: list[str], need_place: list[str], website_down: bool, place: Place | None)`
  - `SurveyIndex.locate(village: str, survey: str) -> list[Place]`: exact-name matches only, else the top fuzzy match (same rule as `agent.find_land` today)
  - `LandRecords.lookup(place: Place, survey: str, hissa: str | None) -> LandResult`
  - `RevenueChecks.blockers(place: Place, survey: str) -> list[dict]` (the existing `{check, status, detail, action, source}`)
  - `RevenueChecks.mutations(place: Place, survey: str) -> list[dict]` (`{kind, status, surveys}`)
  - `Messaging.send_text(to: str, text: str)`, `Messaging.send_file(to: str, data: bytes, mime: str, filename: str)`
  - `Adapters(survey_index, land, revenue, messaging)` dataclass
  - `server.adapters.build(settings: Settings) -> Adapters`
- `demo`:
  - Any village + survey resolves to one `Place` with `place_name="DEMO RECORD, not real"`.
  - Owners come from a settable `owner_names` list, default `["ರಾಮಪ್ಪ (ಮಾದರಿ / DEMO)"]`, extent `2.30.0`.
  - All blockers green; no mutations.
  - `messaging` is a `LogMessaging` that appends to `.sent`.
- `public` wraps:
  - `rtc_reader.locate` + `bhoomi.place_name` (SurveyIndex),
  - `bhoomi.open_survey/hissas/owners` (LandRecords; `OSError` → `website_down=True`),
  - `blockers.blockers` + `blockers.parse_mutations(blockers._echawadi(...))` (RevenueChecks).
- `limits.py`:
  - `RateLimiter(rate_per_s: float).wait(portal: str)`: sleeps so a portal never sees more than `rate` requests per second.
  - `TTLCache(seconds: int = 86400)` with `get/put` keyed by `(portal, args)`.
  - The public adapters use both.

- [ ] **Step 1: Write the failing tests** in `tests/test_adapters.py`:
  - `test_demo_land_found`: `build(settings(adapters="demo")).land.lookup(place, "16", "1").found is True`, and the owner extent is `"2.30.0"`.
  - `test_demo_blockers_green`: every status is `"green"`.
  - `test_rate_limiter_spaces_calls`: with `RateLimiter(10.0)`, 3 calls on one portal take ≥ 0.2 s (monotonic clock); calls on different portals don't wait.
  - `test_ttl_cache_expires`: `put` at t=0, `get` at t=86399 hits, at t=86401 misses (injected clock).
  - `test_public_land_portal_down`: patch `bhoomi.open_survey` to raise `OSError`; `lookup(...).website_down is True` and `found is False`.
- [ ] **Step 2:** Run `.venv313/bin/pytest tests/test_adapters.py -q`. Expected: FAIL (import error).
- [ ] **Step 3:** Implement `ports.py`, `demo.py`, `public.py`, `limits.py`, `build()`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit: `"Ports and adapters: demo and public, portal rate limit and 24h cache"`.

### Task 3: Database schema

**Files:**
- Create: `server/db.py`, `tests/test_db.py`

**Interfaces:**
- Produces:
  - `server.db.metadata`, with tables exactly as in spec §6: `users`, `assignments`, `worklist_items`, `cases`, `persons`, `land`, `checks`, `heir_results`, `documents`, `consents`, `audit_log`, `conversations`.
  - Plus these columns:
    - `persons.relation` ∈ `{"deceased","mother","child"}`;
    - `cases.stage` (text);
    - `cases.review_reason` (text, nullable);
    - `cases.read_back_at`, `cases.visit_done_at`, `cases.done_at`, `cases.last_tracked_at` (datetime, nullable);
    - `cases.religion`, `cases.will`, `cases.dispute`, `cases.ancestral`, `cases.date_of_death`, `cases.applicant`;
    - `cases.relinquish` (JSON text);
    - `cases.draft_id` (text, unique per case, for idempotent saves);
    - `conversations.sender_hash` (indexed), `conversations.phone_enc` (Fernet bytes).
  - `server.db.connect(url: str) -> sqlalchemy.Engine`: creates the tables if missing; turns on `PRAGMA foreign_keys` for SQLite.
- Stages, as `server.db.STAGES` (ordered tuple):
  `new, consented, family_recorded, land_found, land_unchecked, checked, confirmed, papers_ready, visit_done, in_progress, other_transfer, done`.

- [ ] **Step 1:** Write the failing tests:
  - `test_connect_creates_tables`: all 12 table names are present in `sqlalchemy.inspect(engine).get_table_names()`.
  - `test_persons_cascade_delete`: deleting a case deletes its persons and checks (`ON DELETE CASCADE`).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `server/db.py`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `"Database schema (SQLAlchemy Core, SQLite now, Postgres-ready)"`.

### Task 4: CaseService, the workflow with server-side gates and audit

**Files:**
- Create: `server/say.py` (moved from `engine/agent.py`: `CHECK_KN`, `STATUS_SAY`, `say_blockers`, `say_heirs`), `server/cases.py`, `tests/test_cases.py`
- Modify: `engine/agent.py` (import `say_*` from `server.say` until Task 7 replaces `Case`)
- Delete: `engine/test_agent.py` (its assertions move into `tests/test_cases.py`)

**Interfaces:**
- Consumes: `Adapters` (Task 2), `db` (Task 3), `heirs`, `papers`, `agent_match`, `tracker.stage`.
- Produces `server.cases.CaseService(engine, adapters, settings)`. Every method takes `actor: str` (`"user:<id>"` or `"wa:<sender_hash>"`), writes one `audit_log` row, and returns a JSON-able dict. Errors come back as `{"error": str}`, except `CaseNotFound` (raised).
  - `create(actor, worklist_item_id: int | None = None, village_code: str | None = None) -> {"id": int}`
  - `consent(actor, case_id, given: bool)`: `given=False` stores nothing else
  - `record_family(actor, case_id, *, draft_id: str | None, deceased_name, deceased_sex, date_of_death=None, religion="hindu", will=False, dispute=False, ancestral=False, spouse=None, mother=None, applicant=None, children: list[dict] = (), relinquish: list[str] = ())`
    - Replaces the persons rows.
    - Resets `read_back_at` and `confirmed_at`.
    - The same `draft_id` again is a no-op returning `{"saved": True, "duplicate": True}`.
    - Duplicate names → `{"error": "names must be unique: <name>"}`.
  - `find_land(actor, case_id, village, survey, hissa=None, place=None)`: same return keys as today's `agent.Case.find_land` (`found`, `need_hissa`, `need_place`, `website_down`, `deceased_on_rtc`, `say`). Sets `cases.village_code` once found.
  - `check_blockers(actor, case_id) -> {"blockers": [...], "say_kn": str}`: stores rows in `checks`.
  - `compute_heirs(actor, case_id) -> {"heirs": [...], "say_kn": str} | {"needs_review": str}`: stores `heir_results` with `heirs.RULES_VERSION`.
  - `read_back(actor, case_id) -> {"say_kn": str}`
  - `confirm(actor, case_id)`
  - `make_papers(actor, case_id) -> {"document_id": int}`: PDF bytes stored on disk under `PAUTI_FILES` (default `files/`), sha256 in `documents`.
  - `mark_visit_done(actor, case_id)`: requires `papers_ready`.
  - `track(actor, case_id)`: uses `tracker.stage` on the adapters' owners/mutations, stores a `checks` row (kind `"tracking"`), updates the stage.
  - `forget(actor, case_id)`: deletes the case rows and files; keeps one `audit_log` row `"forgotten"` with no names.
  - `case_view(case_id) -> dict`: the nested family in today's `case` dict shape, so `papers.render` and `heirs` keep working.
  - `pack_bytes(case_id) -> bytes`
- Gates (exact error strings):
  - `"no consent yet"`
  - `"read back first"`
  - `"confirm first"`
  - `"papers first"` (for `mark_visit_done`)

- [ ] **Step 1: Write the failing tests** in `tests/test_cases.py` (demo adapters, `sqlite:///:memory:`):
  - `test_no_family_before_consent`
  - `test_ask_hissa_not_guess`: demo land with two hissas → `need_hissa == ["1","2"]`
  - `test_heirs_widow_son_daughter`: shares `{"ಲಕ್ಷ್ಮಮ್ಮ":"1/3","ರವಿ":"1/3","ಕಾವ್ಯ":"1/3"}`
  - `test_papers_need_readback_and_confirm`
  - `test_family_change_resets_confirmation` (Review Focus 2)
  - `test_owner_mismatch_flagged`: `deceased_on_rtc is False`
  - `test_land_portal_down_continues` (Review Focus 3)
  - `test_muslim_needs_review`
  - `test_forget_removes_rows_and_file`
  - `test_audit_row_per_action`: 6 actions → 6 `audit_log` rows with that `actor`
  - `test_family_save_idempotent`: same `draft_id` twice → 1 set of persons rows
  - `test_readback_names_release_deed`: `say_kn` contains `"ಬಿಡುಗಡೆ ಪತ್ರ"` when `relinquish=["ಕಾವ್ಯ"]`
- [ ] **Step 2:** Run `.venv313/bin/pytest tests/test_cases.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement `server/say.py` and `server/cases.py`. Port the logic from `engine/agent.py` `Case` methods; no new rules.
- [ ] **Step 4:** Run `.venv313/bin/pytest tests -q`. Expected: PASS (legacy checks included).
- [ ] **Step 5:** Commit: `"CaseService: workflow, server-side gates, audit, idempotent family save"`.

### Task 5: Auth, roles, village scoping, admin CLI

**Files:**
- Create: `server/auth.py`, `server/admin.py`, `tests/test_auth.py`

**Interfaces:**
- Consumes: `db` (Task 3), `Settings`.
- Produces:
  - `hash_password(pw: str) -> str` (`hashlib.scrypt`, n=2**14, r=8, p=1, 16-byte salt, stored `scrypt$salt$hash`)
  - `check_password(pw: str, stored: str) -> bool` (constant-time compare)
  - `make_token(user_id: int, secret: str, ttl_s: int = 43200) -> str` (HMAC-SHA256, `"<uid>.<exp>.<sig>"`)
  - `read_token(token: str, secret: str, now: float | None = None) -> int | None`
  - `LoginLimiter(max_fails: int = 5, window_s: int = 900).allowed(key: str) -> bool`, `.fail(key)`, `.reset(key)`
  - `villages_for(engine, user) -> set[str] | None` (`None` = all, for `supervisor` and `admin`)
  - FastAPI dependency `current_user(request) -> dict`, which reads the `pm_session` cookie (HttpOnly, SameSite=Lax, Secure when not localhost)
  - Roles: `operator`, `officer` (both village-scoped), `supervisor` (read-only, all villages), `admin`
- CLI `python -m server.admin`:
  - `add-user --name --phone --role --password --village <code>...`
  - `import-worklist FILE.csv` (columns `village_code,survey,hissa,owner_name`; read with `utf-8-sig`)
  - `seed-demo`: one officer `demo/demo`, village `DEMO`, 3 demo work-list items

- [ ] **Step 1:** Write the failing tests:
  - `test_password_roundtrip`, `test_wrong_password_false`
  - `test_token_expired_none`
  - `test_token_tampered_none`
  - `test_login_limiter_blocks_after_5`
  - `test_officer_villages_scoped`: an officer assigned `{"V1"}` gets `{"V1"}`; a supervisor gets `None`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `auth.py` and `admin.py`.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5:** Commit: `"Auth: scrypt passwords, signed sessions, login limiter, roles, village scope, admin CLI"`.

### Task 6: HTTP API

**Files:**
- Create: `server/api.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: `CaseService` (Task 4), auth (Task 5), `Adapters` (Task 2).
- Produces `server.api.create_app(settings: Settings, adapters: Adapters | None = None) -> FastAPI`. Routes (JSON; all except login need a session):
  - `POST /api/login {phone, password}` → sets the cookie; `POST /api/logout`
  - `GET /api/me`
  - `GET /api/worklist?village=&stage=`: items + case stage, scoped
  - `POST /api/worklist/import` (multipart CSV; admin)
  - `POST /api/cases {worklist_item_id?}`, `GET /api/cases/{id}` (`case_view` + stage + checks)
  - `POST /api/cases/{id}/{action}` for `consent | family | land | blockers | heirs | readback | confirm | papers | visit-done | track | forget` → the matching `CaseService` method
  - `GET /api/cases/{id}/pack` (`application/pdf`)
  - `GET /api/cases/{id}/audit`
  - `GET /api/dashboard`: counts per village per stage, cases older than 30 days not at `done`, `review_reason` counts (supervisor/admin)
  - `GET /healthz`
- Errors:
  - not in the user's villages → 404;
  - wrong role → 403;
  - CaseService `{"error"}` → 409, except "names must be unique" → 422;
  - unhandled → 500 without a stack trace in the body.
- `supervisor` gets 403 on every POST except login/logout.
- Per-user API limit: 120 requests per minute (the same sliding window as `LoginLimiter`, keyed by user id), over the limit → 429.

- [ ] **Step 1: Write the failing tests** (`TestClient`, demo adapters, temp SQLite):
  - `test_login_sets_cookie_and_me`
  - `test_unauthenticated_401`
  - `test_full_case_flow_to_pdf`: response bytes start with `b"%PDF"`
  - `test_other_village_case_is_404` (Review Focus 1)
  - `test_supervisor_cannot_post_403`
  - `test_duplicate_names_422` (Review Focus 4)
  - `test_family_save_idempotent` via the API, same `draft_id` (Review Focus 5)
  - `test_import_worklist_excel_bom` (Review Focus 6): CSV bytes `b"\xef\xbb\xbfvillage_code,survey,hissa,owner_name\nDEMO,16,1,ರಾಮಪ್ಪ\n"` → 1 item, `owner_name == "ರಾಮಪ್ಪ"`
  - `test_dashboard_counts_by_stage`
  - `test_gate_error_409`: papers before confirm
  - `test_rate_limit_429`: the 121st request inside a minute returns 429
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `server/api.py`.
- [ ] **Step 4:** Run `.venv313/bin/pytest tests -q`. Expected: PASS.
- [ ] **Step 5:** Commit: `"HTTP API: scoped cases, worklist import, dashboard, pack download"`.

### Task 7: Agent on CaseService, plus the hand-off to the officer

**Files:**
- Modify: `engine/agent.py`:
  - Remove the `Case` class.
  - Add `AgentTools(service, case_id, actor)` with the same tool names, each calling `CaseService`.
  - Add the tool `request_visit`.
  - `main()` builds a `CaseService` on `sqlite:///agent-cli.db` with adapters from settings.
- Create: `tests/test_agent_tools.py`

**Interfaces:**
- Consumes: `CaseService` (Task 4).
- Produces:
  - `agent.AgentTools(service, case_id: int, actor: str)` with methods `record_consent, record_family, find_land, check_blockers, compute_heirs, read_back, confirm_details, make_papers, track_transfer, forget_case, request_visit`. `TOOLS` gains `request_visit`.
  - `agent.chat(tools: AgentTools, messages, client, log=print) -> str` (same loop, tool dispatch on `tools`).
  - `CaseService.request_visit(actor, case_id) -> {"queued": True}`: needs `land_found`; creates a `worklist_items` row with `source="whatsapp"` and this village, linked to the case. Add it to `CaseService` in this task.
- SYSTEM prompt addition: "If the family wants the village officer to visit, call request_visit."

- [ ] **Step 1:** Write the failing tests, with a fake LLM client returning scripted tool calls:
  - `test_agent_tool_names_match_tools_schema`: every name in `TOOLS` exists on `AgentTools`
  - `test_scripted_tool_sequence_reaches_papers`: a scripted sequence (consent → family → land → heirs → read_back → confirm → papers) ends with a `documents` row
  - `test_request_visit_creates_worklist_item`: `source == "whatsapp"`
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv313/bin/pytest tests -q`. Expected: PASS. Also run one live scripted chat: `PAUTI_ADAPTERS=demo .venv313/bin/python engine/agent.py --script ~/Documents/tech4bharat/agent-runs/script2.txt`. Expected: the log shows `make_papers`.
- [ ] **Step 5:** Commit: `"Agent runs on CaseService; request_visit hands a WhatsApp family to the officer"`.

### Task 8: WhatsApp on the same server

**Files:**
- Create: `server/whatsapp.py`, `tests/test_whatsapp.py`
- Modify: `server/api.py` (mount the routes)
- Delete: `app/whatsapp.py`, `app/test_whatsapp.py` (tests move)

**Interfaces:**
- Consumes: `CaseService`, `AgentTools`, `agent.chat`, `voice.stt/tts/speakable`, `Messaging` port, `Settings` (`WA_TOKEN`, `WA_PHONE_ID`, `WA_APP_SECRET`, `WA_VERIFY`, `fernet_key`).
- Produces:
  - `GET /webhook` (verify handshake) and `POST /webhook` (signature check, enqueue, 200 at once).
  - `server.whatsapp.WhatsAppMessaging` implements `Messaging` (Graph API calls ported from `app/whatsapp.py`).
  - `server.whatsapp.handle_message(service, tools_factory, wa_id: str, msg: dict, sarvam) -> None`:
    - finds or creates the conversation by `sender_hash = sha256(WA_APP_SECRET + wa_id)[:16]`;
    - stores `phone_enc` with Fernet;
    - runs one agent turn;
    - sends the text, plus audio for voice notes;
    - sends the PDF once.
  - The worker is a daemon thread started on app startup only when the WhatsApp env values are set.

- [ ] **Step 1:** Write the failing tests, porting every assertion from `app/test_whatsapp.py`:
  - signature, handshake, forged 403, voice → text+audio, PDF once, sticker → polite text;
  - `test_no_plain_phone_in_db`: scan every text column of every table for `"919900000001"`; expect none.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement and mount.
- [ ] **Step 4:** Run `.venv313/bin/pytest tests -q`. Expected: PASS.
- [ ] **Step 5:** Commit: `"WhatsApp webhook on the main server, conversations in the database"`.

### Task 9: Jobs: weekly tracking with alerts, retention purge

**Files:**
- Create: `server/jobs.py`, `tests/test_jobs.py`
- Modify: `server/api.py` (start the scheduler thread on startup when `PAUTI_JOBS=1`)

**Interfaces:**
- Consumes: `CaseService.track`, `Messaging`, `Settings`.
- Produces:
  - `run_tracking(service, adapters, settings, now: datetime) -> dict` returning `{"checked": int, "changed": int, "alerts": int}`.
    - Takes cases with stage in `{visit_done, in_progress, other_transfer}` and `last_tracked_at` older than `track_interval_days`, at most `ceil(total/7)` per run (spread over the week).
    - Stage change → `Messaging.send_text` to the case's officer (as a work-list note) and the family (if a WhatsApp conversation exists), using `tracker.SAY[stage]`.
    - `other_transfer` sends at once, marked urgent (`"⚠ "` prefix).
    - Portal error → a `checks` row with status `unknown`, no stage change, no alert.
  - `run_retention(service, settings, now) -> int`: forgets cases with `done_at` older than `retention_days`.
  - `start_scheduler(app_state, interval_s: int = 3600)`: a daemon thread calling both, hourly.

- [ ] **Step 1:** Write the failing tests:
  - `test_tracking_only_after_visit`
  - `test_tracking_spreads_over_week`: 70 due cases → 10 checked per run
  - `test_stage_change_alerts_family_and_officer`
  - `test_other_transfer_alert_is_urgent`
  - `test_tracking_portal_down_no_stage_change` (Review Focus 3)
  - `test_retention_purges_after_90_days_only`: 89 days kept, 91 purged
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv313/bin/pytest tests -q`. Expected: PASS.
- [ ] **Step 5:** Commit: `"Jobs: weekly spread tracking with alerts, retention purge"`.

### Task 10: Officer PWA

**Files:**
- Create: `server/static/index.html`, `server/static/app.js`, `server/static/styles.css`, `server/static/sw.js`, `server/static/manifest.webmanifest`, `server/static/icon-192.png`, `tests/e2e_pwa.mjs`
- Modify: `server/api.py` (serve `/` and `/static/*`)
- Delete: `app/serve.py`, `app/operator.html`, `app/test_serve.py` (their flow is covered by Task 6 and this e2e)

**Interfaces:**
- Consumes: the Task 6 API only.
- Screens (hash routes):
  - `#/login`
  - `#/worklist` (village and stage filters, stage chips)
  - `#/case/<id>`: the 6-step wizard from today's `operator.html`, plus "visit done" and "track"
  - `#/case/<id>/history` (audit timeline)
  - `#/dashboard` (supervisor)
- Kannada first, English second, large touch targets, keeping today's colours.
- Offline:
  - `sw.js` caches the app shell (cache-first) and never caches `/api/*`.
  - Family saves go to `localStorage` key `pm_draft_<caseId>` with a `draft_id` (`crypto.randomUUID()`). They're sent when `navigator.onLine` becomes true, then the draft is cleared on 200.
  - A banner "ಆಫ್‌ಲೈನ್ / Offline: saved on this phone" shows while a draft is pending.

- [ ] **Step 1:** Write the failing e2e test `tests/e2e_pwa.mjs`, using headless Chrome over CDP as already done for `operator.html`:
  - log in as `demo/demo` → work-list shows 3 items → open one → full wizard to the PDF link;
  - set `Network.emulateNetworkConditions offline`, save the family → banner shown → go online → exactly one persons set on the server (`GET /api/cases/<id>`);
  - viewport 390×844: no horizontal scroll (`document.documentElement.scrollWidth <= 390`).
- [ ] **Step 2:** Run `node tests/e2e_pwa.mjs` against `PAUTI_ADAPTERS=demo .venv313/bin/uvicorn server.api:app --port 8780` after `python -m server.admin seed-demo`. Expected: FAIL.
- [ ] **Step 3:** Implement the static files and routes.
- [ ] **Step 4:** Run the e2e and `.venv313/bin/pytest tests -q`. Expected: PASS.
- [ ] **Step 5:** Commit: `"Officer PWA: worklist, case wizard, offline family drafts, history, dashboard"`.

### Task 11: Docker, Render demo, docs

**Files:**
- Create: `Dockerfile`, `.dockerignore`, `render.yaml`, `server/main.py` (`app = create_app(load_settings())`; on first start with `PAUTI_ADAPTERS=demo`, run `seed-demo`)
- Create: `docs/deploy-india-vm.md` (pilot runbook: India-region VM, Docker, HTTPS via Caddy, nightly backup cron, restore steps)
- Modify: `server/admin.py`. Add `backup OUT_FILE`: the SQLite online backup API, then the file Fernet-encrypted with `PAUTI_FERNET_KEY`. Add `restore IN_FILE`.
- Modify: `README.md` (§13 Run it, §16 Status, the repo layout), `docs/hard-questions.md` (#10 privacy and #11 outages now point at the server code)
- Test: `tests/test_backup.py`: `test_backup_restore_roundtrip` (seed-demo → backup → new empty DB → restore → same work-list count; the backup bytes don't contain `"ರಾಮಪ್ಪ"` in clear)

**Interfaces:**
- `Dockerfile`:
  - `python:3.13-slim`;
  - `apt-get install chromium fonts-noto-core` (Kannada glyphs in PDFs);
  - `CHROME=/usr/bin/chromium`;
  - `pip install -r requirements.txt`;
  - `CMD uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
- `render.yaml`: one web service, free plan.
  - env `PAUTI_ADAPTERS=demo`, `PAUTI_JOBS=1`.
  - `PAUTI_SECRET` and `PAUTI_FERNET_KEY` with `generateValue`/`sync: false`.
  - Health check `/healthz`.
- The demo login `demo/demo` is shown on the login screen **only** when `PAUTI_ADAPTERS=demo`.

- [ ] **Step 1:** Write the failing check: `docker build -t pauti . && docker run -d -p 8000:8000 -e PAUTI_SECRET=x -e PAUTI_FERNET_KEY=<generated> pauti`, then `curl -s localhost:8000/healthz` → `{"ok":true}`, then run `node tests/e2e_pwa.mjs` with `BASE=http://localhost:8000`. Expected before the files exist: the build fails.
- [ ] **Step 2:** Implement the Dockerfile, `render.yaml`, `server/main.py`; update the docs.
- [ ] **Step 3:** Run the Step 1 commands. Expected: healthz OK, e2e PASS, and the PDF's text (`pdftotext`) contains `ಕರಡು` (Kannada renders).
- [ ] **Step 4:** Commit: `"Docker image and Render blueprint (demo data only); docs updated"`.
- [ ] **Step 5 (needs the user):** they connect the GitHub repo in Render (Blueprint → `render.yaml`). Then verify the public URL: `/healthz` OK and the e2e passes with `BASE=<render url>`.
