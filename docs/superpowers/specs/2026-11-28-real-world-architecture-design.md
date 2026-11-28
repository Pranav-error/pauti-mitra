# Pauti Mitra: real-world architecture (design)

Date: 28 Nov 2026. Status: draft for approval.

## 1. Intent

Pauti Mitra prepares families for Karnataka's inheritance transfer (pouthi khata), so that the village officer's visit works the first time. The prototype works. This document designs the version that could actually run in Karnataka.

**Nobody knows yet who will own it.** It could be the Revenue Department, an NGO, a service-centre network, us as a company, or a lender. So the design must:

- **work in the worst case** (no government cooperation, no money, public data only),
- **grow into the best case** (adopted by the Revenue Department, official data feeds, state hosting) by swapping parts, not rewriting.

## 2. Scenarios

| | Worst case | Middle | Best case |
|---|---|---|---|
| Owner | Us / an NGO, no government tie-up | A district or taluk administration agrees to a pilot | Revenue Department adopts it as part of e-Pouthi |
| Land data | Public Bhoomi View RTC page (form-walking, rate-limited) | Same, plus a data-sharing letter allowing it | Bhoomi web services on the State Data Centre (as banks have had since 2012) |
| Court cases / mutations | Public e-Chawadi pages | Same | Official RCCMS / mutation services |
| Family data | Typed by the officer, or told to the agent | Same | Pre-filled from Kutumba (family registry, about 5.8 crore people, APIs, departments join by Government Order) |
| Where cases come from | Families who reach out; service centres | The officer's list of dead-owner records (from Aadhaar seeding), shared as a file | A daily feed of new deaths from e-Janma, matched to RTC owners |
| Officer login | Our own login (phone + OTP or password) | Same, accounts created per village | Government single sign-on |
| Hosting | Render/Railway (demo, made-up data only); an India-region VM for any real data | India-region VM or the district's server | State Data Centre / NIC, or a MeitY-empanelled cloud |
| Language AI | Sarvam's hosted API | Same | An open-weight model self-hosted in India (data never leaves the state), or Sarvam under a government contract |
| Channels | Operator app, WhatsApp test number | WhatsApp Business number, printed packs | Plus an IVR phone line for feature phones, inside e-Pouthi / Seva Sindhu |
| Money | Free tiers, Sarvam credits | District budget or CSR grant; ~Rs 3-8.5 per voice case, Rs 0 per operator case | Government budget line |

**Design rule:** everything in the right-hand columns plugs into the same core as the left-hand column.

## 3. Goals, non-goals, anti-goals

**Goals:**
- One core that runs in every scenario above.
- The village officer's work-list first. Most families will be reached by an officer, not by an app.
- Mobile-first and Kannada-first, and usable with poor connectivity.
- Every decision traceable: which data, which rules version, who confirmed, when.
- Cheap to run: the operator path costs no AI money.

**Non-goals:**
- Doing the legal transfer itself. The government's app does the OTPs and the MR.
- Dividing the land.
- Personal laws we have not built rules for: those go to review.
- Replacing Bhoomi, e-Chawadi or e-Pouthi.

**Anti-goals** (failure even if it "works"):
- **Storing Aadhaar numbers or OTPs.**
- **The AI deciding who inherits.**
- **Family data leaving India**, or sitting on a free US host.
- **Hitting government portals so hard that they slow down for everyone else.**
- **Lock-in** to one vendor, one AI model or one data source.
- **A daughter's share disappearing quietly.**

## 4. Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. One application with swappable connectors** (a modular monolith: "ports and adapters") | One codebase, one deploy, easy for a small team or a government data centre to run. Connectors swap per scenario | **Chosen** |
| B. Microservices (separate services for agent, channels, connectors, jobs) | Scales well, but needs a team to operate and secure; overkill at taluk or district scale | Rejected for now; A's module boundaries let us split later if load demands |
| C. Build inside the government's systems (e-Pouthi) | Best integration, but only possible after adoption | Kept as the end state: the core is packaged as a library (rules, papers, checks) that e-Pouthi could call |
| D. A no-code WhatsApp platform plus spreadsheets | Fast, but the rules engine and gates live outside it; data residency is unclear | Rejected |

## 5. Architecture (approach A)

```
                 ┌──────────────────────── Channels ─────────────────────────┐
                 │ Officer PWA (mobile web) │ WhatsApp │ IVR (later) │ Supervisor dashboard │
                 └────────────┬───────────────────┬──────────────────────────┘
                              │ HTTPS (JSON API)  │ webhook
                 ┌────────────▼───────────────────▼──────────────────────────┐
                 │ API layer: FastAPI. Auth, roles, village scoping, audit log │
                 ├─────────────────────────────────────────────────────────────┤
                 │ Core (pure Python, no network or disk):                      │
                 │   case workflow + gates, heir rules, papers, read-back text, │
                 │   tracker stages, name matching                              │
                 ├─────────────────────────────────────────────────────────────┤
                 │ Ports (interfaces) ──► Adapters (pick per scenario)          │
                 │   LandRecords   : BhoomiPublicPage | BhoomiService | Demo    │
                 │   RevenueChecks : EChawadiPublic | RCCMSService | Demo       │
                 │   FamilyRegistry: None | Kutumba                             │
                 │   DeathEvents   : None | CsvWorklist | EJanmaFeed            │
                 │   SurveyIndex   : SQLite crawl | official master             │
                 │   Auth          : LocalOtp | GovernmentSSO                   │
                 │   Messaging     : WhatsAppCloud | Log | IVR                  │
                 │   Speech / LLM  : SarvamAPI | SelfHosted                     │
                 │   Files         : LocalDisk | ObjectStore                    │
                 ├─────────────────────────────────────────────────────────────┤
                 │ Database: SQLite (demo, pilot) → PostgreSQL (production)     │
                 │ Jobs: in-process scheduler (pilot) → a queue worker (scale)  │
                 └─────────────────────────────────────────────────────────────┘
```

**The existing code maps in directly:**

| Existing code | Becomes |
|---|---|
| `heirs.py`, `papers.py`, `agent_match.py`, the `say_*` text, the tracker stage logic | Core |
| `bhoomi.py`, `blockers.py`, `tracker.track()` | The public-page adapters |
| `agent.py` | The conversation service. Its tools call the same core actions the API exposes |
| `voice.py` | The speech adapter |
| `whatsapp.py` | The messaging adapter plus its webhook route |
| `serve.py`, `operator.html` | Replaced by the API and the officer PWA |
| `rtc_reader.py` | The photo route, behind the "find the land" step |

## 6. Data model

| Table | Key fields | Notes |
|---|---|---|
| `users` | id, name, phone, role (operator / officer / supervisor / admin), active | Officers belong to villages |
| `assignments` | user_id, village_code | An officer sees only their villages' cases |
| `worklist_items` | id, village_code, survey, hissa, owner_name, source (csv / e-Janma / walk-in / WhatsApp), status | Where cases come from |
| `cases` | id, worklist_item_id, village_code, stage, rules_version, created_by, consent_at, confirmed_at, confirmed_by | `stage` follows the case-state diagram |
| `persons` | id, case_id, parent_id, name, sex, alive, spouse_name, is_deceased_owner | The family tree, as rows |
| `land` | case_id, dist/taluk/hobli/vlg codes, survey, hissa, extent, checked_at, source | Owners stored as a snapshot |
| `checks` | case_id, kind (blocker / ownership / tracking), status, detail, source, fetched_at | Every live lookup, timestamped |
| `heir_results` | case_id, rules_version, json, needs_review_reason | Recomputed when the family changes |
| `documents` | case_id, kind (pack), path, sha256, created_at | The PDF |
| `consents` | case_id, given, by, channel, at, withdrawn_at | Delete = withdraw + purge |
| `audit_log` | at, user_id, case_id, action, detail | Who viewed or changed what |
| `conversations` | case_id, channel, sender_hash, messages json | WhatsApp / voice history; no phone number stored in clear |

**PII handling:**
- Names and relations are needed.
- Phone numbers are stored only as a salted hash, plus an encrypted column for sending replies.
- Aadhaar is never stored.
- After the case is closed (RTC done), the data is purged after a retention period (proposed: 90 days, owner's call).

## 7. Main flows

1. **Work-list:**
   - An admin imports a CSV of dead-owner records (middle case), or the e-Janma adapter adds deaths daily (best case), or a walk-in / WhatsApp family creates one (worst case).
   - Each item resolves to village codes through the survey index.
2. **Officer case (PWA):**
   - open item → consent → family (pre-filled from Kutumba when available, else typed) → land check → blockers → heirs → read-back → confirm → PDF (print or WhatsApp to the family) → mark "visit done" → tracking.
   - The gates are enforced in the API (no papers without confirmation), not only in the screen.
3. **Family on WhatsApp:**
   - The same case actions, driven by the agent.
   - The family's WhatsApp case can be handed to the village officer's list ("I want the officer to visit").
4. **Tracking job:**
   - Only for cases marked "visit done": weekly, spread over the week.
   - Stage change → notify the officer, and the family on WhatsApp.
   - `other_transfer` (someone else's sale is pending) → an urgent alert.
5. **Supervisor dashboard** (Tahsildar / district): counts per village by stage, cases stuck over N days, needs-review reasons.

## 8. Load on government portals (feasibility)

- **Scale:** 48 lakh records. If the state clears them over 3 years, that's about 4,400 new cases a day.
- **Cost per case on public pages** (counted in the code):
  - Bhoomi: 1 page load + 9 form steps = ~10 requests (`bhoomi.py`);
  - e-Chawadi: 1 court-case + 1 mutation + 2 e-Pouthi = 4 requests (`blockers.py`);
  - so ~14 requests per new case.
- **New cases:** 4,400 a day × 14 = ~62,000 requests a day.
- **Tracking:** one check is ~11 requests (Bhoomi + mutation register). At, for example, 1 lakh open cases checked weekly, that's ~14,300 checks a day, or ~1.6 lakh requests a day.
- **Worst case (public pages):**
  - cap requests (proposed: 1 per second per portal),
  - cache each lookup for 24 h,
  - run tracking at night,
  - track only after the visit.

  That supports a taluk or district pilot, not the whole state.
- **Best case:** state scale needs the official services. This number is the argument we take to the Revenue Department.

## 9. Frontend

- **One officer app:** a progressive web app (installable, works on cheap Android phones), Kannada first with English, large touch targets.
  - **Offline:** the family can be entered with no signal, and is synced when online. Live checks wait for the connection.
- **Screens:**
  - login,
  - my work-list (filter by village and stage),
  - the case wizard (the current 6 steps),
  - case detail (timeline from the audit log),
  - the tracker list,
  - the supervisor dashboard (read-only aggregates).
- **Tech: my call, open to change.** Plain HTML + JS + a service worker, no build step. React would add build tooling without changing what officers see, and the pages are forms.

## 10. Security

- **HTTPS** everywhere.
- **Sessions:** short-lived, with a phone OTP or password login (worst case) or government SSO (best case).
- **Access:** role checks plus village scoping on every query; tested.
- **Audit log** of every read and write of a case.
- **Encryption:** an encrypted column for phone numbers; disk encryption on the host.
- **WhatsApp** signature check (already built).
- **Secrets** only in the environment.
- **Rate limits** on the API.
- **Backups:** daily, encrypted, kept in India.

## 11. Deployment

| Stage | Where | Data |
|---|---|---|
| Demo now | Render / Railway free tier, one Docker container, SQLite | Made-up demo records only (`PAUTI_DEMO=1`) |
| Independent pilot | India-region VM (e.g. AWS Mumbai or an Indian provider), Docker, SQLite or Postgres, nightly backup | Real families, with consent; public-page adapters |
| Government | State Data Centre / NIC, Postgres, the government's login | Official adapters |

**The same container image runs everywhere.** Only environment settings choose the adapters.

## 12. Phases

| Phase | Build | Done when |
|---|---|---|
| 1. Core and API | Move logic into core + ports, FastAPI, SQLite schema, auth (local), roles, audit, gates in the API | Existing tests pass against the API; the role and village-scope tests pass |
| 2. Officer PWA | Work-list, case wizard, offline family entry, case detail, Kannada first | An officer can do a full case on a phone, also after losing signal mid-entry |
| 3. Jobs and channels | Weekly tracker job + alerts, WhatsApp on the same server, hand-off from WhatsApp to the officer | A stage change reaches the officer and family |
| 4. Deploy | Dockerfile, Render demo, India-VM runbook, backups | A public demo URL with demo data |
| 5. Government adapters (needs agreements) | Kutumba pre-fill, Bhoomi/RCCMS services, e-Janma work-list, SSO | Each switches on by configuration |

## 13. Left to the builder

- Exact table and column names, and the migrations tool.
- The PWA's layout details within the screens listed.
- The scheduler library.
- The OTP provider for the pilot login.

## 14. Open (owner decisions, not blocking phase 1-4)

- The retention period after a case closes (proposed: 90 days).
- Whether family-facing WhatsApp is in the first pilot, or officer-only first.
- The funding source, which decides the pilot host.
