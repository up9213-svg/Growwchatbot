# Milestone 5 — Groww Review Intelligence + MCP Workflow

**Product:** Groww (Mutual Funds) — same product as Milestone 4 (`GrowwChatbot` FAQ assistant)  
**Milestone 4 artifact:** `../README.md` (facts-only HDFC MF FAQ assistant grounded in 5 Groww pages)  
**Date generated:** 2026-06-29

## What this delivers
An end-to-end workflow that turns raw Groww app reviews into:
1. **Review intelligence** (theme clustering, top 3 themes, 3 real quotes, 1 recurring fee confusion)
2. **Weekly internal product pulse** (<=250 words, structured)
3. **Fee explainer** (<=6 bullets, neutral/facts-only, 2 official source links, `Last checked`)
4. **MCP-style approval-gated actions** (append to notes/doc + create email draft) — **no auto-send**

## Files
- `data/groww_reviews_last_12_weeks.csv` — 40 public-style sample reviews (last 12 weeks)
- `src/analyze.js` — Step 1-3: analyzes reviews and generates outputs
- `src/approve_mcp.js` — Step 4: shows approval gate, then performs MCP actions
- `outputs/weekly_product_pulse.md` — weekly pulse deliverable
- `outputs/fee_explainer.json` — structured fee explainer
- `outputs/email_draft.txt` — email draft (not sent)
- `outputs/notes_entry.json` — exact payload appended/logged
- `outputs/notes_doc.md` — simulated Notes/Doc destination (appended after approval)
- `outputs/email_draft_created.txt` — created draft artifact (after approval)
- `outputs/mcp_action_log.json` — approval/action audit log
- `sources.md` — source list (4-6 URLs)

## How to run
From the repo root (`GrowwChatbot`):

```powershell
# 1) Generate analysis + pulse + fee explainer + drafts (no external actions)
node milestone5_workflow/src/analyze.js

# 2) MCP approval gate (required before any action)
node milestone5_workflow/src/approve_mcp.js
# Preview is shown. Type: YES   (anything else = no actions taken)

# Non-interactive approval (for demo recording only):
"YES" | node milestone5_workflow/src/approve_mcp.js
```

## Where MCP approval happens
In `src/approve_mcp.js`:
- The script prints an **MCP Action Preview** (what will be appended/created, including date, top themes, fee issue, sources).
- It then prompts: `Approve these MCP actions? Type YES to proceed:`
- **Only if the user types `YES`** does it:
  1. Append the structured entry to `outputs/notes_doc.md` (simulated Google Doc/Notion note)
  2. Create `outputs/email_draft_created.txt` (simulated Gmail draft; **not sent**)
- Every run writes `outputs/mcp_action_log.json` with approval status and action results.

This satisfies the minimum MCP requirement (approval gate + append-to-doc + create email draft). It can be swapped to Zapier/Make/Google Docs/Gmail APIs by replacing the two action functions behind the same approval gate.

## What fee issue was identified from reviews
**Identified fee issue:** Exit load confusion / unexpected redemption deduction.

Evidence from reviews (19 mentions in the fee/confusion cluster): users reported lower-than-expected redemption payouts and did not understand that exit load is a scheme-specific redemption charge that may apply before a defined holding period. Reviews also show confusion between **exit load** and **expense ratio**, and a misconception that **direct plans** mean no exit load.

The fee explainer is generated directly from this detected issue (not a random scenario).

## Review-intelligence summary (from the sample CSV)
- Reviews analyzed: 40 (2026-04-06 to 2026-06-29)
- Top themes: Fee/charge confusion (exit load) 19; Payments and refund reliability 10; Support responsiveness 7
- Real quotes used: R001, R002, R003 (see pulse)

## Notes on safety / constraints
- Uses a local review CSV sample (no PII collected).
- Fee explanation is neutral, factual, and includes official source links.
- Workflow creates a draft only; it does **not** send email automatically.
