# What the government gains: research notes

Researched 2026-12-12. Secondary sources unless marked. Items we could not verify are listed at the end, and none of them are used in the deck or README.

**Mentor guidance, 2026-12-12:** lead with land sales (A), then conversion fees (C), then scheme money (B). **Do not pitch section 3 (transparency):** a government client will not want it. Section 3 stays here as research only; it is not in the deck or README.

## 1. The size of the problem

- **52.55 lakh** land holdings still exist in the names of deceased farmers, rendering them ineligible for central schemes such as PM-Kisan. Officials were directed to transfer them free of charge within six months; about 20,000 transfers were completed in the previous month. Revenue Minister Krishna Byre Gowda, PTI, 23 July 2025 (page read): <https://www.theweek.in/wire-updates/national/2025/07/23/mds7-ka-minister-pension-fraud.html>
- Centre's PM-KISAN clarification: states should update land records for succession in a time-bound manner: <https://fw.pmkisan.gov.in/Documents/ClarificationsrelatingtoClauses.pdf>
- Average **2.1 owners per RTC** (2025 draft discussion document): <https://cdnbbsr.s3waas.gov.in/s3d69116f8b0140cdeb1f99a4d5096ffe4/uploads/2025/07/20250730596089689.pdf>

## 2. Revenue levers

### A. Sales unlocked after a clean transfer (strongest)

- Stamps and registration receipts, 2024-25: about **₹22,353 crore** against a ₹26,000 crore budget (CAG provisional accounts, March 2025; seen through search results, PDF not opened): <https://cag.gov.in/uploads/state_accounts_report/account-report-MKI-Mar-2025-P-06811f7f1a2eef4-38090589.pdf>
- Rates (blogs, not official; confirm on Kaveri): sale about 5% stamp duty plus 1% registration on value, plus cess and surcharge. Family release and gift deeds pay a small fixed fee instead, so the revenue arrives when heirs **sell**. <https://cleartax.in/s/stamp-duty-and-registration-charges-in-karnataka>
- Rural share of registrations rose from about 30% to nearly 50% after 2020; rural registration revenue up about 67% from 2020-21 to 2022-23; overall about ₹18,000 crore in 2022-23 (unnamed officials, Deccan Herald; sources disagree on the exact share):
  - <https://www.deccanherald.com/india/karnataka/karnataka-sharp-rise-in-rural-property-registrations-1228734.html>
  - <https://www.deccanherald.com/india/karnataka/rural-land-demand-nets-record-property-registration-revenue-in-karnataka-2707978>
- **Scenario, not a forecast.** Inputs marked (A) are our assumptions; a pilot would replace them.

  | Step | Value |
  |---|---|
  | Holdings | 52.55 lakh |
  | Share sold after clearing (A) | 1% = 52,550 |
  | Average sale value (A) | ₹10 lakh |
  | Sales | ₹5,255 crore |
  | Duty and fees at 6% (floor, before cess and surcharge) | **₹315 crore** |
  | As a share of 2024-25 receipts | about 1.4% |

  Sensitivity: 0.5% sold gives about ₹158 crore, 2% about ₹631 crore, at the same ₹10 lakh.

### B. Scheme money (PM-Kisan)

- ₹6,000 a year in three instalments. Arithmetic: every 1 lakh dead-owner records still being paid is ₹60 crore a year. **How many are actually paid is unknown.**

### C. Conversion fees and unauthorised diversion (possible add-on, not built)

- Conversion applications rose 71%, from 4,331 to 6,338: <https://www.deccanherald.com/india/karnataka/demand-for-farmland-conversion-spikes-in-karnataka-1154838.html>
- CAG: conversion fine of ₹103.08 crore leviable but not levied (2008 report, partly contested by the department): <https://cag.gov.in/uploads/old_reports/state/Karnataka/2008/Revenue/Revenuve_%20Karnataka_2008/rev-chap_4.pdf>
- CAG Haveri: 27 agricultural lands diverted before permission, shortfall ₹75.78 lakh: <https://cag.gov.in/uploads/download_audit_report/2016/Chapter_5_Land_Revenue_Karnataka_Report_No_5_of_2016_on_Revenue_Sector.pdf>
- Our map-overlap checks could flag mismatched land use. Roadmap idea only.

### D. Limits

- The pouthi mutation itself is free by order, so there is no fee income from it. All revenue is indirect.
- Land revenue (tax) is too small to lead with: ₹177.53 crore in 2010-11 (CAG, old): <https://www.cag.gov.in/uploads/download_audit_report/2016/Chapter_7_Land_Revenue_Karnataka_Revenue_Sector_Report_3_2015.pdf>

## 3. Transparency and corruption (hypothesis, not a finding)

Evidence the problem exists:
- Bantwal deputy tahsildar arrested for allegedly taking ₹20,000 to approve a pauti khata entry: <https://www.deccanherald.com/india/karnataka/lokayukta-arrest-3-including-deputy-tahsildar-for-accepting-bribe-3680054>
- Shivamogga deputy tahsildar arrested over ₹30,000 for a pahani extract (news reports, individual arrests).
- Mysuru Upalokayukta: most cases were revenue officials delaying property documents: <https://www.deccanherald.com/india/karnataka/upalokayukta-takes-up-221-pending-cases-of-mysurudistrict-3659924>
- Revenue Minister: "Lakhs of khatas are pending": <https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fadmit-corruption-in-revenue-dept-but-not-all-are-corrupt-minister-3454067>
- Opinion: confusion pushes farmers to agents: <https://www.deccanherald.com/opinion/bribes-and-lost-lands-why-karnataka-must-reform-its-revenue-department-3389521>

Our hypothesis: a clear checklist, visible shares and a visible case stage remove the reasons to pay agents. **No evidence found that tools like ours reduce bribes;** a pilot would measure days-to-RTC and complaints.
- In the prototype: audit log of every action, case stage tracker.
- Not built: supervisor alert for cases stuck beyond N days.
- Wording for officials: transparency and traceability.

## 4. National context (different methods, do not add together)

- Litigation about 0.5% of GDP (Daksh); up to 1.3% of GDP locked in land disputes (McKinsey, via press); land about two-thirds of pending cases (World Bank 2007): <https://sg.news.yahoo.com/millions-cases-stuck-courts-show-urgent-land-reform-133539111.html>
- Caution from our own notes: a Delhi HC study says records drive only 13.6% of property cases, so we do not claim to clear courts.

## 5. Funding

- IndiaAI Mission money goes to Sarvam itself (compute for its models), not to apps built on Sarvam. Sources conflict on grant versus equity.
- Sarvam Startup Programme (March 2026): 6 to 12 months of API credits, priority support, "Powered by Sarvam" display. Company credits, not government money: <https://www.sarvam.ai/startup-program>
- No government grant for third-party apps on Sarvam found. Eligibility terms not checked.

## 6. Not verified, not used

- "Rs 442 cr PM-Kisan paid to dead farmers in Karnataka" (Deccan Herald headline): page returned 403, so the figure, year and source are unverified.
- 11.8 lakh potentially fraudulent social security pensions: real headline (PTI), but no confirmed link to dead land owners.
- No bribery survey for khata or mutation, no per-year agricultural sale-deed count, no split of transactions by inheritance, nothing on crop-loan eligibility after mutation.
