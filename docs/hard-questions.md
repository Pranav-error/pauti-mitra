# Hard questions

Questions a judge, a revenue officer or a family will ask, with our answer and the evidence. Status as of 28 Nov 2026.

- **Green:** built and tested, or answered with a source.
- **Needs people:** code can't close it; what's needed is listed.

## Law and correctness

**1. What if the heir list is wrong?** Green.
- Heirs come from tested rules, not the AI: `engine/heirs.py`, 11 tests, each checked against a deliberately broken version.
- The family hears the heir list read back, in exact text written by code, and must say yes before papers are made (`read_back`, `confirm_details`).
- The pack says it is not a legal decision; the revenue office decides.

**2. Muslim, Christian, ancestral land, a will?** Green.
- *Christian:* built from the Indian Succession Act 1925, ss.33-40. The spouse takes 1/3. Children share the rest equally. A predeceased child's share goes to their branch (s.40). If only grandchildren are alive, each gets an equal share (s.38).
- *Muslim:* sent to the revenue office with the reason. The Shariat Act 1937 s.2 leaves agricultural land out. Madras and Kerala amended that; we found no Karnataka amendment, so which law applies is the office's call. We don't guess.
- *Parsi:* sent to review (ss.50-56 not built).
- *Ancestral land:* sent to review with the reason. It needs the s.6 notional partition, and daughters are coparceners (Vineeta Sharma, 2020).
- *A will:* sent to review.

**3. Deaths before 2005?** Green.
- *Self-acquired land:* the 1956 Act's Class I rules give daughters equal shares, so the date doesn't change the answer.
- *Ancestral land:* that's where the 2005 amendment matters, and it goes to review (see 2).

**4. Isn't the affidavit draft legal advice?** Green for the pack's wording, but it still needs one lawyer's review.
- It's marked "DRAFT: the Nadakacheri or a notary must finalise".
- It now warns that leaving out an heir in a sworn affidavit is an offence, and that the person left out can later undo the transfer.
- **Needs people:** one lawyer to read the Kannada wording.

## Family and fairness

**5. What if the family leaves someone out?** Green as far as code can go.
- The agent always asks about daughters, including married ones, and about the children of any child who died.
- The affidavit lists every member and carries the false-affidavit warning.
- The government's own notice period for objections is the real check.
- We can't verify family members ourselves, and we say so.

**6. What if a daughter is pressured into giving up her share?** Green.
- She goes on the RTC first, always.
- Only an existing co-owner can give up a share, and only by a **registered release deed** at the Sub-Registrar. A 2026 Karnataka High Court case note says an unregistered relinquishment was held invalid.
- The pack and the agent's code-written text both say this, and that nobody can do it for her.
- *This was a bug:* earlier versions treated it as a simple consent during the transfer.

**7. What if the family is fighting?** Green.
- Disputes go to the revenue office.
- Everyone goes on the RTC jointly first, so the family doesn't need to agree on dividing the land to start.

## Fraud and misuse

**8. Can a land grabber use this?** Green.
- It only reads public Bhoomi data and makes papers with no legal force.
- The transfer needs Aadhaar OTPs from every heir, done by the government's own app.

**9. Are you making owner names easier to find?** Green.
- They are already public on Bhoomi's View RTC page.
- Demos use a clearly labelled made-up record (`PAUTI_DEMO=1`), never a real owner as "the deceased".

## Privacy

**10. Where is the family's data, and under what consent?** Green.
- Both the agent and the officer app ask for consent first; the server refuses to save anything before it (`server/cases.py`).
- "Delete my data" removes the case rows, the chat history and the papers. The audit log keeps only that a deletion happened, with no names.
- A finished case is deleted automatically 90 days after the transfer is done.
- WhatsApp phone numbers are stored only hashed (to find the chat) and encrypted (to reply), never in clear.
- Officers log in and see only their own villages; every action is in the audit log.
- We never ask for Aadhaar numbers or OTPs.
- e-Pouthi lookups report only whether a record exists, never heirs' Aadhaar or mobile numbers.
- Tested in `tests/test_cases.py`, `tests/test_api.py`, `tests/test_whatsapp.py` and `tests/test_jobs.py`.

## Technology

**11. You read a government website. What if it's down or changes?** Green for outages; a real data agreement is still needed.
- Lookups retry once.
- If Bhoomi is down, the case carries on and the land is marked "not yet checked" in the pack (tested).
- Public portals get at most 1 request a second from us, and answers are reused for 24 hours (`server/adapters/`).
- If a portal is down during weekly tracking, the case's stage is left as it was and no alert is sent (tested).
- **Needs people:** for production, an agreed data feed from the Revenue Department.

**12. Does the voice work for rural speakers?** Partly measured; real speakers still needed.
- *Measured:* simulated village phone audio (8 kHz phone quality, heavy noise, speech 20% faster), with Sarvam's speech model saaras v4 given our domain words. Accuracy was 96% on phone-quality audio, 93% with noise, and 95% with noise plus fast speech.
- *Weakest case:* short number answers ("ಒಂದು" heard as "ಬಂದು").
- *Safety nets:* the hissa is checked against Bhoomi's list for that survey number, and nothing is final without the read-back.
- **Needs people:** recordings from 3 or 4 real speakers (older people, North Karnataka, mixed Urdu, Marathi or Telugu).

**13. Does reading an RTC photo work?** Measured. Photos are a helper, not the main route.

| Input | Free reader finds the record | Sarvam finds the village |
|---|---|---|
| Clean Bhoomi image | 80% | 97.5% |
| Phone-like copy | 32.5% (17.5% before we added straightening) | 40% (on 10 copies) |

- So the main route is the officer's list (they already know the survey number) or the family saying village and survey number.
- **Needs people:** 5 real phone photos of printed RTCs, to confirm the simulated copies are realistic.

**14. Why AI at all?** Green.
- The law is plain code; the AI only runs the conversation.
- Facts that matter (heirs, blockers, the read-back) are sentences written by code that the AI reads out word for word. We added this after the AI twice turned correct facts into wrong sentences: once inventing a court case, once saying a daughter had already given up her share.

## Money

**15. What does one case cost?** Green, measured from one full demo case: 19 model calls, 52.5k input and 7.6k output tokens, 2,296 characters spoken, 43 s of user audio.

| | Low price | High price |
|---|---|---|
| AI model | Rs 0.33 | Rs 1.24 |
| Voice out | Rs 2.30 | Rs 6.89 |
| Voice in | Rs 0.36 | Rs 0.36 |
| **Total per case** | **about Rs 3** | **about Rs 8.5** |
| Text only (operator app) | Rs 0.33 | Rs 1.24 |

- The range exists because Sarvam's own pages list different prices.
- Speaking the replies is most of the cost.

**16. Why wouldn't the government build this itself?** Green as positioning.
- It could. We position Pauti Mitra as a part of its own e-Pouthi drive, not a competitor.
- The officer's visit works the first time because the family is already prepared.

**17. Won't brokers and middlemen resist?** Strategy only.
- Likely. Going through official channels (village officer, service centres) is the answer.
- Code can't change this.

## Proof and scope

**18. How do you know it works?** Needs people.
- The success measure is whether the officer's first visit produces an MR number.
- No real family or officer has used it yet.
- **Needs people:** one village officer or service-centre operator, and 2 or 3 families.

**19. Only Karnataka?** Green.
- The inheritance law is central, so the rules carry over.
- What changes per state is the land-records portal connector (`engine/bhoomi.py`, `engine/blockers.py`).

**20. Families want to divide the land.** Green for scope.
- The pack shows each heir's area on paper: share × the deceased's extent on the RTC.
- It explains the separate next step: a registered partition deed, then the 11E sketch / podi.
- We don't do the division itself, and we say so.

## Needs people (what code can't close)

1. One lawyer: the affidavit wording (#4).
2. Recordings of 3 or 4 real speakers (#12).
3. 5 phone photos of printed RTCs (#13).
4. One village officer or service-centre operator, and 2 or 3 families (#18). This also answers trust.
5. For production: a data agreement with the Revenue Department (#11).
