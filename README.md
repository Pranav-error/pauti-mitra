# Pauti Mitra (ಪೌತಿ ಮಿತ್ರ)

**A Kannada voice agent and operator tool that gets a family ready to move a dead person's land record (RTC) into the heirs' names, so the government's process goes through on the first visit.**

Tech4Bharat (GAVS 2026), Theme 1: Real Estate and Land, problem 1.2: land records too unclear to sell, inherit or borrow against. Shortlisted (Top 100) for the prototype round.

**Live demo:** https://pauti-mitra-demo.onrender.com (log in with `demo` / `demo`; made-up records only; the first visit can take a minute to wake the free server).

<p align="center">
  <a href="demo-video/videos/PautiMitra-launch-film.mp4"><img src="docs/screenshots/film-preview.gif" alt="Pauti Mitra launch film preview" width="100%"></a>
  <br><em>Silent preview. Click for the full 2:35 film with narration and music.</em>
</p>

**Videos:** [launch film](demo-video/videos/PautiMitra-launch-film.mp4) (2:35, narrated) and a [captioned walkthrough](demo-video/videos/PautiMitra-walkthrough-captioned.mp4) (3:06). The WhatsApp scene in the launch film is a simulated preview. Since 18 Dec 2026 the WhatsApp agent runs on Meta's test number (text and Kannada voice notes, verified numbers only); it is not on a public business number yet. Scenarios and numbers in the film are labelled as such; records shown are made up.

**Screenshots** (made-up records):

| Work-list | Heirs, shares worked out by rules | Read-back to the family |
|---|---|---|
| ![Work-list](docs/screenshots/worklist.jpg) | ![Heirs](docs/screenshots/heirs.jpg) | ![Read-back](docs/screenshots/readback.jpg) |

| Consent first | Papers pack | Vetted answers, by tap or voice |
|---|---|---|
| ![Consent](docs/screenshots/consent.jpg) | ![Pack](docs/screenshots/pack.jpg) | ![Answers](docs/screenshots/answer.jpg) |

*Photos: the welcome panel shows Vidhana Soudha, Bengaluru ([pin](https://in.pinterest.com/pin/1086986060052683692/)); the work-list banner ([pin](https://in.pinterest.com/pin/853221091918612827/)) and case banner ([pin](https://in.pinterest.com/pin/411797959665662888/)) are illustrative farmland photos. All come via Pinterest; photographers and licences are not identified. This is a student demo, and any photo can be removed on request.*

*Logo icon: "land-plot" from [Lucide](https://lucide.dev), ISC licence.*

---

## The pitch in 30 seconds

**The problem.** Over 52 lakh land holdings in Karnataka still sit in the names of dead farmers ([PTI, 23 Jul 2025](https://www.theweek.in/wire-updates/national/2025/07/23/mds7-ka-minister-pension-fraud.html)). The state is moving them to the heirs, free of charge, door to door. Families still arrive unprepared.

**What we change.** We do not make the government faster. We change what arrives at the counter.

| | Before | After |
|---|---|---|
| **1. Complete application** | Heirs missed, often daughters | Every heir and exact share, computed by tested code; the family confirms a read-back |
| **2. Problems found early** | A court case or pending sale shows up at the counter | Live Bhoomi and e-Chawadi checks before the visit |
| **3. Kannada voice** | Forms and portals need reading and typing | Speech in, spoken Kannada out, on the officer's phone or WhatsApp |

**Why the government gains** (expected, not yet measured):
- **More land can be sold or mortgaged, and a sale pays duty.** A family release or gift deed pays only a small fixed fee, but a sale pays about 5% stamp duty plus 1% registration on the land's value (plus cess and surcharge; rates from [ClearTax](https://cleartax.in/s/stamp-duty-and-registration-charges-in-karnataka), a blog, confirm on Kaveri). Karnataka's stamps and registration receipts were about **₹22,353 crore in 2024-25** against a ₹26,000 crore budget ([CAG, provisional](https://cag.gov.in/uploads/state_accounts_report/account-report-MKI-Mar-2025-P-06811f7f1a2eef4-38090589.pdf)).
- **Fees on land that changes use (next step, not built).** State audits repeatedly find conversion fines and compounding fees not levied: ₹103 crore leviable but not levied in the 2008 report, partly contested by the department ([CAG](https://cag.gov.in/uploads/old_reports/state/Karnataka/2008/Revenue/Revenuve_%20Karnataka_2008/rev-chap_4.pdf)). Conversion applications rose 71% in one year ([Deccan Herald](https://www.deccanherald.com/india/karnataka/demand-for-farmland-conversion-spikes-in-karnataka-1154838.html)). Our map-overlap checks could later flag land used differently from its record.
- **Money reaches the right families.** Land in a dead person's name makes the family ineligible for schemes such as PM-Kisan, and the Centre has told states to update succession records ([PM-KISAN clarification](https://fw.pmkisan.gov.in/Documents/ClarificationsrelatingtoClauses.pdf)). The state set a six-month target to move these titles free of charge; our tool prepares the files that drive needs.

**Scenario, not a forecast** (our assumptions are marked; a pilot would replace them): of the 52.55 lakh holdings, if only **1% (52,550)** are sold after the record is cleared, at an **assumed ₹10 lakh each**, that is ₹5,255 crore of sales and at least **₹315 crore** of duty and fees (6%), about 1.4% of one year's receipts. Every 1 lakh dead-owner records still being paid PM-Kisan at ₹6,000 a year is ₹60 crore a year (arithmetic; how many are paid is not known).

**Who pays (a hypothesis, not yet tested).** Families: free. We have not spoken to any payer, so we claim none. Funded pilots with village officers and local partners (legal-aid groups, NGOs, CSR or grants) come first, and the pilot would show where the value lands: families and local helpers, lenders if cleared land becomes loan-ready, and government through fewer failed visits and land that can be sold again. Prices are not set.

---

## Contents

1. [The problem](#1-the-problem)
2. [What Pauti Mitra does](#2-what-pauti-mitra-does)
3. [Who uses it: two flows](#3-who-uses-it-two-flows)
4. [Architecture](#4-architecture)
5. [How a case moves](#5-how-a-case-moves)
6. [Components](#6-components)
7. [Design rules: code decides, AI talks](#7-design-rules-code-decides-ai-talks)
8. [Heir rules covered](#8-heir-rules-covered)
9. [The papers pack](#9-the-papers-pack)
10. [Measured results](#10-measured-results)
11. [Trust, privacy and safety](#11-trust-privacy-and-safety)
12. [Limits and what we don't do](#12-limits-and-what-we-dont-do)
13. [Run it](#13-run-it)
14. [Repo layout](#14-repo-layout)
15. [Key research](#15-key-research)
16. [Status](#16-status)

---

## 1. The problem

- About **48 lakh land records (RTCs) in Karnataka** still list an owner who has died. Village officers flagged them during Aadhaar seeding ([IIHS evaluation for DoLR, p.16](https://cdnbbsr.s3waas.gov.in/s3d69116f8b0140cdeb1f99a4d5096ffe4/uploads/2025/07/20250730596089689.pdf)).
- Until the record moves to the heirs (the **pouthi khata**, an inheritance mutation), the family can't sell the land, divide it, borrow against it or claim schemes tied to land.
- The state already runs a doorstep campaign and the e-Pouthi drive. Families still stall on:
  - not knowing who the legal heirs are,
  - missing documents (the family tree certificate alone takes about 14 days),
  - disputes,
  - heirs who can't be reached for the Aadhaar OTPs,
  - daughters being left out.

  Each failed visit costs the officer and the family another trip.

### What we change: before and after

Pauti Mitra does not make the government's process faster. It changes what the family and the officer bring to it. Three changes:

| | Before | After (what the prototype does) |
|---|---|---|
| **1. A complete application** | The family does not know who the legal heirs are. Heirs are missed, often daughters. A missed heir can challenge the transfer later. | The family is asked about every child, married daughters too. Heirs and exact shares come from the Act, written as code with tests. A share is given up only by that heir's own registered deed. |
| **2. Problems found before the visit** | A court case, a pending sale or a missing paper shows up at the counter, and the family makes another trip. | Live Bhoomi and e-Chawadi checks run first. Blockers are shown with the reason, and one pack lists every paper. |
| **3. Reachable by voice, in Kannada** | Forms and portals assume reading and typing. A family in a village needs someone to do it for them. | Speech in and out, on the officer's phone or WhatsApp. Common process questions get vetted fixed answers. |


Government-gain research with sources, scenario and unverified items: [docs/government-gains-research.md](docs/government-gains-research.md). More, with sources: [docs/problem.md](docs/problem.md). How Karnataka's process works: [docs/karnataka-system.md](docs/karnataka-system.md).

## 2. What Pauti Mitra does

Pauti Mitra **does not replace the village officer**. It prepares the family *before* the officer's visit, so that one visit is enough:

| Step | What happens | How |
|---|---|---|
| 1. Consent | The family agrees to their details being saved, only to prepare their papers | Asked first; nothing is saved before it |
| 2. Family | Who died, religion, will, dispute, ancestral land, spouse, mother, every child (married daughters included), children of any child who died | Kannada conversation (voice or text), or the officer types it in |
| 3. Land | Village + survey number (+ hissa) is matched to the government's codes, and Bhoomi's live RTC gives the current owners | Survey index + Bhoomi View RTC |
| 4. Check | Is the person who died actually on this RTC? If not, stop: wrong survey number, or an older pouthi comes first | Name match on Bhoomi's owner table |
| 5. Blockers | Pending revenue court case, a transfer already in progress, an e-Pouthi already filed | Live e-Chawadi lookups |
| 6. Heirs | Who inherits and what share, with each heir's area on paper | Tested rules code (Hindu Succession Act; Indian Succession Act for Christians) |
| 7. Read-back | The exact names, shares and land are read back; the family must say yes | Code-written Kannada text |
| 8. Papers | One bilingual PDF: heirs and shares, blockers, checklist, OTP-day list, family tree drawing, affidavit draft, next steps | `papers.py` |
| 9. Track | After the visit: not started, in progress, done (all heirs on the new RTC), or **someone else's sale is pending** | Bhoomi + e-Chawadi mutation register |

**Ask a process question, by text or by voice.** Families and officers ask general questions ("what documents?", "how long?", "is a married daughter an heir?") in any wording: Kannada, English, mixed, or Kannada typed in English letters. A **Lyzr agent** (gpt-4o) only decides which of our **23 vetted answers** in [`kb/faq.json`](kb/faq.json) fits, or "none". The family always gets our own fixed text, in Kannada and English, never generated words; the screen shows which question was answered, and a spoken version (Sarvam) can be played. Anything not clearly matched, about the family's own shares, off-topic, or an injection attempt gets "ask at the Nadakacheri". Questions nobody could answer appear on the supervisor dashboard, so new vetted answers can be added.

**Karnataka's order is kept:** every heir goes on the RTC jointly first. Dividing the land (a registered partition deed, then the 11E sketch / podi) is a separate, later step, so the family does not need to agree on the split to start.

## 3. Who uses it: two flows

### A. Village officer or service-centre operator (main route)

The officer already has the government's list of dead-owner records, so they know the survey number. They use the **operator app** on a laptop; there's no AI in this path, so it costs **Rs 0 per case**. This covers families who can't read or don't use a smartphone.

```mermaid
sequenceDiagram
  actor F as Family
  actor O as Officer / operator
  participant App as Operator app
  participant Tools as Tools (code)
  participant Gov as Bhoomi + e-Chawadi (live)
  O->>F: Explains consent
  F-->>O: Agrees
  O->>App: Consent, family tree, village + survey
  rect rgba(168, 85, 247, 0.28)
  Note over App,Gov: CHANGE 2: problems found BEFORE the visit
  App->>Tools: find_land
  Tools->>Gov: RTC owners
  Gov-->>Tools: Owners (is the deceased on it?)
  App->>Tools: check_blockers, compute_heirs
  Tools->>Gov: Court cases, pending mutations, e-Pouthi
  Tools-->>App: Blockers (green/amber/red/unknown) + heirs and shares
  end
  rect rgba(168, 85, 247, 0.28)
  Note over F,App: CHANGE 1: every heir counted, family confirms
  App-->>O: Read-back text (code-written Kannada)
  O->>F: Reads it aloud
  F-->>O: "Yes, correct"
  end
  O->>App: Confirm, make pack
  App-->>O: PDF pack (print)
  Note over O,F: Visit day: OTPs from every heir, MR number issued
  O->>App: Track transfer (later)
  App->>Gov: Mutation register + RTC owners
  App-->>O: In progress / done / someone else's sale pending
```

### B. Family on WhatsApp (voice first)

A family member sends Kannada voice notes. The agent asks one question at a time, speaks its replies, and sends the PDF when it's ready.

```mermaid
sequenceDiagram
  actor F as Family (WhatsApp)
  participant WA as WhatsApp webhook
  participant STT as Sarvam saaras (speech to text)
  participant A as Agent (sarvam-105b + tools)
  participant TTS as Sarvam bulbul (text to speech)
  rect rgba(168, 85, 247, 0.28)
  Note over F,TTS: CHANGE 3: Kannada voice in, spoken Kannada out
  F->>WA: Voice note (Kannada)
  WA->>WA: Check Meta signature, reply 200 at once
  WA->>STT: Audio
  STT-->>A: Kannada text
  A->>A: Tool calls (record_family, find_land, check_blockers, compute_heirs, read_back...)
  A-->>WA: Reply text
  WA->>TTS: Reply (fractions spelled out)
  TTS-->>WA: mp3
  WA-->>F: Text + spoken reply
  end
  Note over F,A: After the read-back and "yes"
  A-->>WA: make_papers
  WA-->>F: PDF pack (sent once)
```

## 4. Architecture

```mermaid
flowchart TB
  subgraph CH["Channels"]
    WA["WhatsApp webhook<br/>server/whatsapp.py"]
    OP["Officer app (PWA)<br/>server/static, works offline for family entry"]
    CLI["Terminal chat<br/>engine/agent.py"]
  end

  subgraph LANG["Language (Sarvam)"]
    STT["Speech to text<br/>saaras:v4 + domain keyterms"]
    TTS["Text to speech<br/>bulbul:v4-flash, Kannada voice"]
  end

  subgraph AG["Agent"]
    LLM["sarvam-105b with tool calling<br/>asks, explains, reads code-written text"]
    CASE[("CaseService + database<br/>server/cases.py, SQLite now, PostgreSQL later<br/>gates, audit log, saved only after consent")]
  end

  subgraph TOOLS["Tools: code decides"]
    CON["record_consent / forget_case"]
    FAM["record_family"]
    LAND["find_land<br/>survey index + bhoomi.py"]
    BLK["check_blockers<br/>blockers.py"]
    HEI["compute_heirs<br/>heirs.py"]
    RB["read_back / confirm_details"]
    PAP["make_papers<br/>papers.py -> PDF"]
    TRK["track_transfer<br/>tracker.py"]
  end

  subgraph ASK["Process questions"]
    RT["Lyzr agent (gpt-4o)<br/>picks one vetted answer id, or none"]
    FAQ[("kb/faq.json<br/>23 vetted answers, Kannada + English")]
  end

  subgraph READ["RTC photo reader (built and measured, not yet wired into chat)"]
    T1["Tier 1: Tesseract + rules<br/>rtc_reader.py, free"]
    T2["Tier 2: Sarvam document intelligence<br/>only when tier 1 fails"]
  end

  subgraph DATA["Data"]
    BH["Bhoomi View RTC (live)<br/>current owners per survey/hissa"]
    EC["e-Chawadi (live)<br/>RCCMS cases, mutation register, e-Pouthi"]
    SI[("Survey index<br/>~9M survey numbers to portal codes<br/>not in repo, PAUTI_DB")]
  end

  WA -->|voice note| STT --> LLM
  WA -->|text| LLM
  CLI --> LLM
  LLM --> TTS --> WA
  LLM <-->|"same tools, same gates"| CASE
  OP -->|"HTTP API, login, village scope"| CASE
  OP -->|"Ask: text, or voice via speech to text"| RT
  LLM -->|ask_procedure| RT
  RT -->|id| FAQ
  CASE --> CON & FAM & LAND & BLK & HEI & RB & PAP & TRK
  LAND --> SI
  LAND --> BH
  BLK --> EC
  TRK --> BH & EC
  T1 -.->|fails| T2
  T1 & T2 -.-> SI
```

The officer app and the AI agent call **the same case service**, so the same rules apply to both: no saving before consent, no confirmation before the read-back, no papers before confirmation, and any family change needs a fresh read-back. The only difference is who fills in the facts: the officer by typing, or the agent from the conversation.

Everything runs as **one server** (`server/`, FastAPI). Land, court-case and messaging lookups go through swappable connectors (`server/ports.py`): `demo` (made-up records) and `public` (live Bhoomi and e-Chawadi, at most 1 request a second per portal, cached 24 hours). Official government connectors (Kutumba family registry, official Bhoomi/RCCMS access, e-Janma deaths, state login) plug into the same slots later; they need agreements with the departments, so they are not built.

## 5. How a case moves

The order is enforced in code, not left to the AI:

```mermaid
stateDiagram-v2
  [*] --> Consent
  Consent --> NoData: family says no
  NoData --> [*]
  Consent --> Family: yes (only now is anything saved)
  Family --> Land: village + survey (+ hissa)
  Land --> Land: several hissas or villages: ask, never guess
  Land --> Stop: deceased not on this RTC
  Stop --> Land: corrected survey / hissa
  Land --> LandUnchecked: Bhoomi down (case continues)
  Land --> Checks
  LandUnchecked --> Checks
  Checks --> Review: will, dispute, ancestral land, Muslim/Parsi owner
  Checks --> ReadBack: heirs computed
  Review --> ReadBack: pack carries the reason
  ReadBack --> Family: any fact changed (read-back reset)
  ReadBack --> Confirmed: family says yes
  Confirmed --> Papers: PDF pack
  Papers --> Tracking: after the officer's visit
  Tracking --> Done: all heirs on the new RTC
  Consent --> Deleted: delete my data, any time
```

**Gates in code:**
- `record_family` refuses without consent.
- `confirm_details` refuses without a `read_back`.
- `make_papers` refuses without confirmation.
- Any change to the family resets the read-back.

## 6. Components

| Layer | Component | What it does | State |
|---|---|---|---|
| Server | [`server/cases.py`](server/cases.py) | The case service: the only writer of case data. Enforces the gates, writes an audit row for every action (no names in it), stores the family as rows, keeps the heir result with the rules version | Built, tested |
| | [`server/api.py`](server/api.py) + [`server/auth.py`](server/auth.py) | HTTP API. Officer login (scrypt passwords, signed session cookie, 5 failed logins then a 15-minute wait), roles (operator, officer, supervisor read-only, admin), each officer sees only their villages (another village's case is a 404), 120 requests a minute per user, work-list CSV import (Excel files ok), supervisor dashboard (including questions we could not answer) | Built, tested |
| | [`server/jobs.py`](server/jobs.py) | Daily job: checks a seventh of the visited cases each day, so each is tracked weekly. A stage change notifies the family on WhatsApp and the officer's work-list; someone else's pending sale is marked urgent. Deletes a case 90 days after the transfer is done | Built, tested |
| | [`server/lyzr.py`](server/lyzr.py), [`kb/faq.json`](kb/faq.json) | Process questions: sends the question (long numbers stripped) and the list of vetted questions to the Lyzr router agent, then returns our fixed answer for the id it picks, or "ask the Nadakacheri". Voice questions go through Sarvam speech to text; spoken answers are made once per answer and cached. At most `ASK_DAILY_CAP` paid calls a day. Unanswered questions are logged for supervisors (30 days) | Built, tested; live eval in 10 |
| | [`server/db.py`](server/db.py), [`server/admin.py`](server/admin.py) | Tables (SQLite now, PostgreSQL by changing `DATABASE_URL`). Admin commands: add users, import the work-list, seed demo data, encrypted backup and restore | Built, tested |
| Channels | [`server/static/`](server/static/) | Officer app (PWA, installable on a phone): work-list with stage filters and an Ask box (type or 🎤 speak a question, hear the answer), the 6-step case screen, history, dashboard. Kannada first, large buttons. Saves the family on the phone when offline and sends it once when back online | Built, tested in headless Chrome |
| | [`server/whatsapp.py`](server/whatsapp.py) | Meta Cloud API webhook on the same server. Checks the `X-Hub-Signature-256` signature, answers 200 at once, handles each message in a worker thread. Voice note in: text plus spoken reply out. PDF sent once. The phone number is stored only hashed and encrypted | Built, tested offline; needs Meta values |
| | [`engine/agent.py`](engine/agent.py) | The agent loop (sarvam-105b, `reasoning_effort=low`) with 12 tools: 11 case-service calls plus `ask_procedure` for general process questions. Terminal chat, `--script` for scripted runs, `PAUTI_DEMO=1` for a made-up land record | Built |
| Language | [`engine/voice.py`](engine/voice.py) | Speech to text with `saaras:v4` and domain keyterms (ಹಿಸ್ಸಾ, ಸರ್ವೆ ನಂಬರ್, ಪೌತಿ...). Text to speech with `bulbul:v4-flash`, voice `chaitra_kn_conversation`. Spells out fractions before speaking. `--roundtrip` scores speech recognition | Built |
| Tools | [`engine/heirs.py`](engine/heirs.py) | Heir rules engine: returns heirs and exact fractions, or raises `NeedsReview` with the reason | Built, 11 tests |
| | [`engine/bhoomi.py`](engine/bhoomi.py) | Walks Bhoomi's public View RTC form (no login, no captcha) to get the current owners, extents and flags. One retry on timeout | Built, live |
| | [`engine/blockers.py`](engine/blockers.py) | e-Chawadi: pending RCCMS court case (red), mutation in progress (amber), e-Pouthi already filed (amber, presence only). A failed lookup is `unknown`, never green | Built, live |
| | [`engine/papers.py`](engine/papers.py) | Renders the bilingual pack to HTML, then to PDF with headless Chrome | Built |
| | [`engine/tracker.py`](engine/tracker.py) | Stage after the visit: `not_started`, `in_progress`, `other_transfer` (someone else's sale or gift is pending: warn), `done` | Built, live |
| | [`engine/agent_match.py`](engine/agent_match.py) | Spelling-insensitive name match (Kannada or English, ignores initials) for "is the deceased on this RTC?" | Built |
| RTC reading | [`engine/rtc_reader.py`](engine/rtc_reader.py) | Tier 1: Tesseract `kan+eng` plus layout rules. Straightens tilted photos, reads header fields, survey, hissa, MR history and liability words, then fuzzy-matches the village to portal codes | Built, measured |
| | Sarvam document intelligence | Tier 2, only when tier 1 fails | Measured (see 10); not yet wired into the chat channels |
| Data | Bhoomi View RTC | Live current owners | Public portal |
| | e-Chawadi | Live RCCMS, mutation register, e-Pouthi. Returns HTML cards, which we parse | Public portal |
| | Survey index | About 9M survey numbers mapped to district/taluk/hobli/village codes, from the author's cadastral crawl | **Not in this repo** (`PAUTI_DB`) |

**Agent tools:** `record_consent`, `record_family`, `find_land`, `check_blockers`, `compute_heirs`, `read_back`, `confirm_details`, `make_papers`, `track_transfer`, `forget_case`, `request_visit` (puts a WhatsApp family on their village officer's work-list), `ask_procedure` (a vetted answer to a general process question; never about this family's heirs, shares or land).

## 7. Design rules: code decides, AI talks

1. **Who inherits is decided by tested code**, never by the language model.
2. **Facts are spoken as code-written sentences.** Tools return a `say_kn` field (blockers, heirs, read-back, tracking), and the model must say it word for word. We added this after the model, given correct tool results, twice produced wrong sentences: it invented a pending court case from a green check, and it said a daughter had "given up her share".
3. **Unclear cases are never guessed.** Anything the rules don't settle raises `NeedsReview` with the specific legal reason, and goes to the revenue office.
4. **Ask instead of picking.** With several hissas, or several villages of the same name, the tools return a question, not a choice. An early version let the model pass an index and it picked the wrong village.
5. **Owners come from Bhoomi's table, not from reading a photo.** OCR is only used to find the record.
6. **Cheapest path first (the InfrX cascade):** the survey number said aloud, then the free Tesseract reader, then Sarvam document intelligence only when that fails.
7. **Process answers are fixed, reviewed text.** Lyzr only picks which vetted answer fits. We tried generating answers and translating them: on 2026-12-01 machine Kannada turned "auto-mutation" into "auto-gene" and "hissa number" into "participation number", and an AI checker missed some slips. Picking from fixed text removes that whole class of error.
8. **Facts the model passes are typed.** Religion is a fixed list, because a free-text "ಹಿಂದೂ" once sent a Hindu family to review. Numbers from speech ("ಹದಿನಾರು") are converted to digits.

## 8. Heir rules covered

| Owner | Law | What we compute | Sent to the revenue office |
|---|---|---|---|
| Hindu, Jain, Sikh, Buddhist man | Hindu Succession Act s.8, s.10 Rules 1-4 (as amended 2005) | Widow, mother, each child equal (daughters equal), a predeceased son's branch (his widow and children), a predeceased daughter's children | Class II heirs, a predeceased daughter inside a son's branch (Rule 4 is silent), a will, a dispute, ancestral land (s.6 notional partition; daughters are coparceners per *Vineeta Sharma*, 2020) |
| Hindu, Jain, Sikh, Buddhist woman | s.15(1)(a), s.16 Rule 2 | Husband and each child equal; a predeceased child's share to their children | No child or husband (the source-of-property rules apply) |
| Christian | Indian Succession Act 1925, ss.33-40 | Spouse 1/3. The rest to descendants: children equal (s.37); grandchildren equal when all children have died (s.38); per branch for mixed degrees (s.40). s.33A does not apply to Indian Christians | No living descendants (kindred rules) |
| Muslim | n/a | Nothing computed | Always. The Shariat Act 1937 s.2 leaves agricultural land out; Madras and Kerala amended it, and we found no Karnataka amendment |
| Parsi | n/a | Nothing computed | Always (ss.50-56 not built) |

Example, from the tests. A Hindu man leaves a widow, a son, a daughter, and a son who died before him (that son's widow and two children are alive). The widow, son and daughter get **1/4 each**; the dead son's widow and children get **1/12 each**.

## 9. The papers pack

One PDF, Kannada with English:

1. **Heirs and shares:** name, relation (Kannada and English), fraction, %, and **area on paper** (the deceased's extent × share, in acres and guntas).
2. **Blockers on this land:** status, detail, what to do.
3. **Document checklist:** death certificate, family tree certificate (Nadakacheri or Seva Sindhu, about 14 days), current RTC, every heir's Aadhaar.
4. **Aadhaar OTP-day list:** for every heir, a mobile linked to Aadhaar, reachable on the visit day, OTPs done.
5. **Family tree drawing** (SVG); a dashed box means deceased.
6. **Affidavit draft** for the family tree certificate. Marked DRAFT, it lists every member, including married daughters, and warns that leaving out an heir in a sworn affidavit is an offence.
7. **Giving up a share:** a page for any heir who wants to give up a share. Her name goes on the RTC first. Only later, by her own choice, can she give it up, and only through a registered release deed at the Sub-Registrar.
8. **What happens next, and what this pack does not do:** officer visit and OTPs, MR number and notice period, joint RTC, partition later. Plus the cases we don't cover.

Warnings print at the top when the deceased is not on the RTC, when the land could not be checked because Bhoomi was down, or when the case needs review.

## 10. Measured results

All numbers come from runs in this repo's tools. Real RTCs and family data stay local and are never committed.

**Reading RTCs (40 real Bhoomi RTCs, 8 districts):**

| | Village | Survey no. | Owner names | Finds the record | Cost | Time |
|---|---|---|---|---|---|---|
| Tier 1: Tesseract + rules, clean image | 90% | 100% | 46% | **80% exact, 90% in top 5** | Rs 0 | ~4 s |
| Tier 2: Sarvam document intelligence, clean image | 97.5% | 62.5% | 85% | | ~Rs 0.5 | ~5.6 s |
| Cascade (tier 2 only when tier 1 fails: 8 of 40) | | | | **82.5% exact, 90% in top 5** | | |
| Tier 1 on simulated phone photos (tilt, blur, shadow, JPEG) | | | | 17.5% before straightening, **32.5%** after | | |
| Sarvam on simulated phone photos (10) | 40% | 60% | 70% | | | |

So **a photo is a helper, not the main route.** The main route is the officer's list, or the family saying the village and survey number.

**Kannada speech (saaras v4 with keyterms, 10 conversation lines):**

| Audio | Character match |
|---|---|
| Clean (bulbul speaking, saaras transcribing) | 93% (v3); every name exact |
| Phone quality (8 kHz, 300-3400 Hz, 12 kbps) | 96% |
| Phone + heavy background noise | 93% (88% before keyterms and v4) |
| Phone + noise + speech 20% faster | 95% (88% before) |

The weakest case is a short number answer ("ಒಂದು" heard as "ಬಂದು"). Two things catch it: the hissa is checked against Bhoomi's list, and the family hears the read-back.

**Process questions (Lyzr router, live):** `tools/lyzr_setup.py --eval` runs 40 questions against the live agent: colloquial Kannada, Kannada in English letters, English, family-specific ("how many acres do I get?"), off-topic, a bribe question and injection attempts. Three runs on 2026-12-01: **40/40, 39/40, 39/40**. Every miss was a safe "ask the office"; **no wrong answer** in any run. Voice questions recorded the way Chrome (webm) and Safari (mp4) record were heard and matched correctly through Sarvam.

**Cost per case** (one full demo case: 19 model calls, 52.5k input and 7.6k output tokens, 2,296 characters spoken, 43 s of user audio):

| | Low price | High price |
|---|---|---|
| WhatsApp voice case | **about Rs 3** | **about Rs 8.5** |
| Text only | Rs 0.33 | Rs 1.24 |
| Operator app | Rs 0 | Rs 0 |

The range exists because Sarvam's own pricing pages disagree. Speaking replies is most of the cost.

**Tests** (all pass):

| Test | What it covers |
|---|---|
| `engine/test_heirs.py` | 11 cases. Each was also run against a deliberately broken version of the rules, and the test failed as it should |
| `tests/test_cases.py` | Case service: consent gate, ask-don't-guess on hissa, read-back and confirm gates, a family change resets confirmation, owner mismatch, Bhoomi down, Muslim case to review, delete removes rows and PDF, one audit row per action, offline save sent twice is saved once, duplicate names refused |
| `tests/test_api.py` | Login, rate limits, another village's case is 404, supervisor can't change anything, Excel work-list import, dashboard, PDF download, a crash returns no stack trace |
| `tests/test_agent_tools.py` | The agent's tools on the case service, with a scripted fake model; `request_visit` |
| `tests/test_whatsapp.py` | Signature, Meta handshake, forged POSTs rejected, voice in/out, PDF once, no phone number in clear anywhere in the database |
| `tests/test_lyzr.py` | Answers are the vetted text word for word; "none", unknown ids, garbage, a blocked reply or a Lyzr failure all give "ask the office"; numbers never leave our server; the daily cap; unanswered questions logged without numbers and purged after 30 days; voice question to answer, spoken answer made once then cached; bad audio names and oversized recordings refused |
| `tests/test_jobs.py` | Tracking only after the visit, spread over the week, alerts on change, urgent alert for someone else's sale, portal down changes nothing, purge after 90 days only |
| `tests/test_auth.py`, `tests/test_adapters.py`, `tests/test_db.py`, `tests/test_backup.py` | Passwords, sessions, village scope; portal rate limit and cache; tables; encrypted backup and restore |
| `tests/e2e_pwa.mjs` | The officer app in headless Chrome at phone width: login, Ask by text and by voice (fake microphone: record, upload, answer), a full case to the PDF, an offline family save synced once, history, logout clears unsent drafts |
| `engine/tracker.py` | Self-check of the stages, including "a sale is not their pouthi" |

Run all: `.venv313/bin/pytest tests` (105 tests) and `tests/run_e2e.sh` (runs offline: it blanks the Lyzr and Sarvam keys). The Docker image was built and the same browser test passed against it.

## 11. Trust, privacy and safety

- **The AI never decides heirs or blockers.** It reads out code-written results.
- **Nothing is final without the family's "yes" to the read-back,** and the pack says it is not a legal decision: the revenue office decides.
- **Consent first, delete on request.** Nothing touches disk before consent, and "delete my data" removes the case file and the PDF.
- **We never ask for Aadhaar numbers or OTPs.** The OTPs happen in the government's own app on the visit day.
- **e-Pouthi records contain heirs' Aadhaar and mobile numbers.** We only report whether a record exists, never those fields.
- **No phone numbers in file names.** WhatsApp cases are keyed by a salted hash.
- **Webhook authenticity:** every WhatsApp POST must carry Meta's HMAC signature.
- **Demos never use a real person as "the deceased".** `PAUTI_DEMO=1` uses a made-up record marked DEMO.
- **No government data is redistributed:** neither the survey index nor the fetched RTCs.
- **Process questions can't drift.** Families only get our fixed, reviewed answers; long numbers are stripped before a question goes to Lyzr; Lyzr's safety policy also redacts phone numbers and emails; at most `ASK_DAILY_CAP` paid calls a day, so the public demo can't drain the credits.
- **Unanswered questions** are kept 30 days, numbers removed, visible only to supervisors and admins.
- **Secrets** (`SARVAM_API_KEY`, `LYZR_API_KEY`, WhatsApp values) live only in `.env`, which is gitignored, and in the host's environment settings.

Twenty harder questions (trust, law, fraud, cost, scale), with answers and evidence: **[docs/hard-questions.md](docs/hard-questions.md)**.

## 12. Limits and what we don't do

- **Not a legal decision.** It prepares; the revenue office decides.
- **Not covered:** wills, ancestral (joint family) land, disputes, Muslim and Parsi owners, and dividing the land. These are sent to the office with the reason.
- **Real-world checks still needed:**
  - a lawyer's review of the heir rules, the affidavit wording and every legal statement (checklist sent, reply pending),
  - a native Kannada speaker's review of the 23 vetted answers (`kn_reviewed` in `kb/faq.json`),
  - recordings of real rural speakers (dialects, older voices, mixed Urdu, Marathi or Telugu),
  - real phone photos of printed RTCs,
  - a pilot with one village officer and a few families.
- **Data access:** the prototype reads public portals. Production needs an agreed data feed from the Revenue Department.
- **The RTC photo reader** is built and measured, but not yet connected to the WhatsApp and operator flows.
- **The tracker** matches an inheritance entry in the mutation register on ಪೌತಿ / ವಾರಸು. We have only seen sale entries live so far.

## 13. Run it

**Easiest: Docker** (Chromium and Kannada fonts included, demo data):

```bash
docker build -t pauti .
docker run -p 8000:8000 -e PAUTI_SECRET=any-long-secret \
  -e PAUTI_FERNET_KEY=$(python3 -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())") pauti
# open http://localhost:8000, log in with demo / demo
```

**Public demo on Render** (live at the link at the top): connect the repo as a Blueprint (`render.yaml`); it redeploys on every push to `main`. It runs with made-up records only and sets `PAUTI_SECRET` itself; set `PAUTI_FERNET_KEY`, and for Ask `LYZR_API_KEY`, `LYZR_AGENT_ID`, `SARVAM_API_KEY` and `ASK_DAILY_CAP`, in the service's environment settings. A real pilot runs on an India-hosted server instead: see [docs/deploy-india-vm.md](docs/deploy-india-vm.md).

**Without Docker, needs:**
- Python 3.13 (3.10+ for the engine scripts alone).
- Google Chrome, for PDFs.
- Tesseract with the `kan` and `eng` models, for the RTC reader only.

```bash
python3.13 -m venv .venv313 && .venv313/bin/pip install -r requirements.txt
```

**`.env`** (gitignored, never commit it):

```
SARVAM_API_KEY=...         # agent, voice, Sarvam OCR
WA_TOKEN=...               # WhatsApp: system user token
WA_PHONE_ID=...            # WhatsApp: phone number id
WA_APP_SECRET=...          # WhatsApp: app secret (checks Meta's signature)
WA_VERIFY=...              # WhatsApp: any word, also entered in Meta's webhook settings
PAUTI_SECRET=...           # server: signs login sessions (any long random string)
PAUTI_FERNET_KEY=...       # server: encrypts phone numbers and backups (Fernet key)
LYZR_API_KEY=...           # optional: process questions (Lyzr question-router agent)
LYZR_AGENT_ID=...          # written by tools/lyzr_setup.py
```

Set up Lyzr once with `.venv313/bin/python tools/lyzr_setup.py` (creates the router agent and its safety policy). Editing `kb/faq.json` needs no setup run: the question list is sent with every question.


**Environment variables:**

| Variable | What it does |
|---|---|
| `PAUTI_ADAPTERS` | `demo` (made-up records, default) or `public` (live Bhoomi and e-Chawadi) |
| `DATABASE_URL` | Default `sqlite:///pauti.db`; a `postgresql://` URL works too |
| `PAUTI_FILES` | Where the server keeps PDFs (default `files/`, gitignored) |
| `PAUTI_JOBS=1` | Run the daily tracking and retention job |
| `ASK_DAILY_CAP` | Paid Ask calls (Lyzr and speech to text) allowed per day, default 300 |
| `RETENTION_DAYS`, `TRACK_INTERVAL_DAYS`, `PORTAL_RATE` | 90, 7 and 1 request/second by default |
| `SURVEY_DB` | Survey index for the server's `public` connectors (same file as `PAUTI_DB`) |
| `PAUTI_DB` | Path to the survey index SQLite (not in the repo) |
| `PAUTI_CASES` | Where case files and PDFs go (default `cases/`, gitignored) |
| `PAUTI_DEMO=1` | Made-up land record, no network for land and blockers |
| `TESSDATA_PREFIX` | Folder with `kan.traineddata` and `eng.traineddata` (RTC reader) |

**Commands:**

```bash
# The server: officer app + API + WhatsApp webhook. Open http://127.0.0.1:8000
.venv313/bin/python -m server.admin seed-demo        # demo officer (demo / demo) and 3 made-up work-list items
.venv313/bin/uvicorn server.main:app --port 8000

# Admin
.venv313/bin/python -m server.admin add-user --name N --phone P --role officer --password X --village <village code>
.venv313/bin/python -m server.admin import-worklist worklist.csv     # village_code,survey,hissa,owner_name
.venv313/bin/python -m server.admin backup backup.enc

# Kannada chat in the terminal (uses Sarvam)
PAUTI_DEMO=1 .venv313/bin/python engine/agent.py
PAUTI_DEMO=1 .venv313/bin/python engine/agent.py --script my_lines.txt   # one user message per line

# Voice notes as files: each note is one turn, replies saved as .mp3
.venv313/bin/python engine/voice.py note1.ogg note2.ogg

# WhatsApp: set the WA_* values, start the server, expose it through a tunnel
cloudflared tunnel --url http://127.0.0.1:8000       # register <tunnel>/webhook in Meta

# Live checks on real public data (needs PAUTI_DB)
python3 engine/blockers.py 938328 23                 # village LGD code or name, survey
python3 engine/bhoomi.py                             # one live owner lookup
python3 engine/tracker.py cases/<case>.json          # stage of a transfer

# Tests (the engine self-checks run inside pytest too)
.venv313/bin/pytest tests
tests/run_e2e.sh                                     # officer app in headless Chrome

# Process questions (Lyzr)
.venv313/bin/python tools/lyzr_setup.py --ask "ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?"   # one live question
.venv313/bin/python tools/lyzr_setup.py --eval                      # 40-question live check

# Measurement tools
python3 tools/eval_reader.py RTC_DIR $PAUTI_DB        # tier-1 reader vs labels
python3 tools/compare_ocr.py RTC_DIR SARVAM_HTML_DIR  # Tesseract vs Sarvam
python3 tools/photo_sim.py RTC_DIR OUT_DIR            # phone-photo-like copies
python3 tools/stress_stt.py SCRIPT.txt CLIPS_DIR      # speech under phone, noise, speed
python3 tools/make_rtcs.py OUT_DIR 60                 # synthetic labelled RTCs (needs Chrome)
```

**WhatsApp setup (Meta, free test mode):**
1. At developers.facebook.com, create a **Business** app and add the **WhatsApp** product. You get a test number that can message up to 5 numbers.
2. Add the recipient numbers in API Setup.
3. Copy the **Phone number ID** and the **App secret** into `.env`.
4. Create a **system user**, assign it the app, and generate a lasting token with the permissions `whatsapp_business_messaging`, `whatsapp_business_management`, `business_management`. Put it in `.env` as `WA_TOKEN`.
5. Register the webhook URL and the `WA_VERIFY` word, and subscribe to `messages`.

## 14. Repo layout

```
server/
  main.py             ASGI entry point (uvicorn server.main:app)
  api.py              HTTP API, roles, village scope, rate limits
  cases.py            case service: workflow, gates, audit
  auth.py, admin.py   login, users, work-list import, backups
  db.py               tables (SQLite / PostgreSQL)
  ports.py            connector slots; adapters/ = demo and public portals
  jobs.py             weekly tracking with alerts, retention purge
  whatsapp.py         WhatsApp Cloud API webhook
  say.py              Kannada sentences written by code
  lyzr.py             process questions: Lyzr router, voice in, cached speech out
  static/             officer PWA (HTML, JS, service worker)
tests/                pytest suite + e2e_pwa.mjs (headless Chrome)
Dockerfile, render.yaml
engine/
  agent.py            agent loop and its tools (calls the case service)
  heirs.py            heir rules engine        (test_heirs.py)
  bhoomi.py           live RTC owners from Bhoomi
  blockers.py         live e-Chawadi checks
  tracker.py          transfer stage after the visit
  papers.py           bilingual PDF pack
  voice.py            Sarvam speech in / out
  rtc_reader.py       tier-1 RTC photo reader (Tesseract + rules)
  agent_match.py      name matching against RTC owners
kb/
  faq.json            23 vetted answers (English + Kannada) for process questions
  pouthi-process.md   process notes with sources
tools/                measurement: eval_reader, compare_ocr, photo_sim, stress_stt, make_rtcs;
                      lyzr_setup.py + lyzr_eval.json (Lyzr agent setup and 40-question live check)
docs/
  problem.md          the problem, numbers, sources
  karnataka-system.md how pouthi, RTC columns, mutation, RCCMS, podi work; OCR results
  hard-questions.md   20 hard questions, answers, evidence
  design.md, research.md, global-approaches.md, existing-tech.md, gaps-and-plan.md
deck/                 idea submission deck; deck/prototype/ = prototype-round deck (PDF + HTML + screens)
sarvam_check.py       one call to check the Sarvam key
```

## 15. Key research

Full list in [docs/research.md](docs/research.md); other countries in [docs/global-approaches.md](docs/global-approaches.md).

| Reference | Finding | What it means for us |
|---|---|---|
| Karnataka Revenue Department, via [Deccan Herald](https://www.deccanherald.com/india/karnataka/karnataka-has-29-lakh-lands-in-the-name-of-dead-people-3244098), [Hans India](https://www.thehansindia.com/karnataka/govt-launches-special-campaign-to-transfer-land-records-to-heirs-942796) | About 48 lakh RTCs still in dead owners' names; families stall on fees, disputes, unclear heirs, documents | The problem we solve |
| [PRS, Land Records and Titles in India](https://prsindia.org/policy/analytical-reports/land-records-and-titles-india) | 86% of records computerised, only 47% of mutations | The gap is updating records, not storing them |
| [Deininger, Goyal, Nagarajan, J. Human Resources (2013)](https://openknowledge.worldbank.org/server/api/core/bitstreams/9dc8882f-5fbf-5df5-9aca-78a67f413fa4/content) | Karnataka's equal-share reform raised daughters' land inheritance by 22 points, but bias remained | Daughters' shares enforced by rules |
| [Roy, J. Development Economics (2015)](https://ideas.repec.org/a/eee/deveco/v114y2015icp233-251.html) | Families worked around the reform by giving land to sons | Every share shown openly; giving up a share only by her own registered release deed |
| [NCAER, land as collateral](https://ncaer.org/?p=14819) and [EAC-PM, SVAMITVA (2026)](https://eacpm.gov.in/wp-content/uploads/2026/04/Unlocking-property-rights-through-SVAMITVA-Fin-rev.pdf) | Clear title opens formal credit, including for women and poorer households | Impact, and lenders as paying customers |
| [Medhi, Sagar, Toyama, Text-Free UIs, ITID (2007)](https://courses.cs.washington.edu/courses/cse490c/18au/readings/medhi-2007.pdf) and [Patel et al., Avaaj Otalo, CHI (2010)](https://collablab.northwestern.edu/CollabolabDistro/nucmc/PatelEtAl-AvaajOtalo-VoiceForumForSmallFarmers-2010.pdf) | Low-literacy users prefer voice; a phone voice service worked for 51 farmers over 7 months | Voice-first for families; an operator for those without phones |
| [Merigoux et al., Catala, ICFP (2021)](https://arxiv.org/abs/2103.03198) | Law written as testable code; found a bug in an official implementation | Heir rules as tested code, not an LLM guess |
| Japan, mandatory inheritance registration (2024): [Hiroshima City](https://www.city.hiroshima.lg.jp/english/paperwork/1029827/1009917.html), [Real Estate Tokyo](https://www.realestate-tokyo.com/news/inheritance-registration-mandatory) | Unregistered inheritances left land with unknown owners larger than Kyushu; Japan now requires registration within 3 years | Same problem, solved by law plus a simple heir filing; we make the filing easy |
| [Rwanda Land Tenure Regularization, World Bank](https://openknowledge.worldbank.org/server/api/core/bitstreams/d63797f6-e70f-54b9-8dd8-6ab36c658793/content) | 8.4 million parcels registered in 3 years, but later transfers stayed unregistered | A one-time drive isn't enough; updating must stay cheap and local |
| US heirs' property: [Union of Concerned Scientists](https://ucsusa.org/resources/lost-inheritance), [Cambridge](https://www.cambridge.org/core/product/D90A1CBE535C040CFF2A267423FE3A0F) | Unresolved inheritance is a leading cause of Black farmland loss | Unclear heirs cost land; settle them early |
| [Indian Succession Act 1925, Part V ch. II](https://www.advocatekhoj.com/library/bareacts/indiansuccession/6.php) | Christian intestate shares (ss.33-40) | Christian rules in `heirs.py` |

## 16. Status

Shortlisted for the Tech4Bharat 2026 prototype round (submission due 13 Dec 2026).

| Part | State |
|---|---|
| Heir rules (Hindu, Christian; others to review with reason) | Built, 11 tests |
| Live land lookup (Bhoomi) and blocker check (e-Chawadi) | Built, live |
| Agent (Kannada, tools, gates, code-written facts) | Built; full demo case runs end to end |
| Papers pack (bilingual PDF) | Built |
| Kannada voice (speech in, speech out) | Built; measured under phone, noise and speed |
| Server (API, database, login, village scope, audit, gates) | Built; 105 tests in all |
| Officer app (PWA, offline family entry) | Built; tested in headless Chrome at phone width |
| Weekly tracking with alerts, 90-day purge | Built, tested with demo data |
| Docker image, Render demo | Built; live on Render, browser test passed against it |
| Process questions (Lyzr router over 23 vetted answers), by text and voice | Built; live eval 40/40, 39/40, 39/40 with no wrong answers; Kannada answers awaiting native review |
| WhatsApp channel | Built and tested offline; not yet connected to a Meta account |
| Government connectors (Kutumba, official Bhoomi, e-Janma, state login) | Not built: need department agreements; slots ready in `server/ports.py` |
| Transfer tracker | Built, live |
| RTC photo reader | Built and measured; not yet connected to the channels |
| Lawyer review | Checklist of every legal claim sent; reply pending |
| Real speakers, real photos, officer pilot | Not done yet (needs people) |
