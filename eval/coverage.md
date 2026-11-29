# Corpus Coverage — Phase 1 (Loading)

Snapshot date: **29 November 2026** (UTC). All five allowlisted pages fetched successfully with HTTP 200.

| Page | Scheme ID | Bytes | Title |
|---|---|---|---|
| AMC overview | `amc-hdfc` | 252,361 | HDFC Mutual Fund - Latest MF Schemes, NAV, Performance & Returns 2026 - Groww |
| Large Cap | `hdfc-large-cap` | 462,940 | HDFC Large Cap Fund Direct Growth - NAV, Mutual Fund Performance & Portfolio |
| Flexi Cap | `hdfc-flexi-cap` | 508,536 | HDFC Flexi Cap Direct Plan Growth - NAV, Mutual Fund Performance & Portfolio |
| ELSS | `hdfc-elss` | 462,080 | HDFC ELSS Tax Saver Fund Direct Plan Growth - NAV, Mutual Fund Performance & Portfolio |
| Mid Cap | `hdfc-mid-cap` | 500,078 | HDFC Mid Cap Fund Direct Growth - NAV, Mutual Fund Performance & Portfolio |

Raw snapshots: `data/raw/{page_id}.html` + `{page_id}.meta.json`
Page index: `data/processed/pages.jsonl`

---

## Fact coverage matrix

| Fact | Large Cap | Flexi Cap | ELSS | Mid Cap |
|---|---|---|---|---|
| Expense ratio | 0.99% | 0.74% | 1.18% | 0.73% |
| Exit load | 1% within 1 year | 1% within 1 year | **Nil** | 1% within 1 year |
| Minimum SIP | ₹100 | ₹100 | ₹500 | ₹100 |
| Minimum lumpsum | ₹100 | ₹100 | ₹500 | ₹100 |
| Lock-in | — | — | **3 years** (“3Y Lock-in”) | — |
| Risk level | Very High | Very High | Very High | Very High |
| Benchmark | NIFTY 100 Total Return Index | NIFTY 500 Total Return Index | NIFTY 500 Total Return Index | NIFTY Midcap 150 Total Return Index |
| AUM / fund size | ₹37,466.30 Cr | ₹1,10,441.27 Cr | ₹15,108.43 Cr | ₹1,00,687.07 Cr |
| Statement download | Not covered | Not covered | Not covered | Not covered |

AMC-level facts available on the overview page:
- Total AUM: ₹9,33,671 Cr (as of end of last quarter)
- Incorporation date: 10 Dec 1999
- AMC name, sponsor, trustees, CIO, MD/CEO, compliance officer, investor service officer

---

## Chunking result (Phase 2)

`data/processed/chunks.jsonl` contains **46 chunks**:

| Page | Facts | Sections | Table rows | Total |
|---|---:|---:|---:|---:|
| `amc-hdfc` | 2 | 1 | 0 | 3 |
| `hdfc-large-cap` | 8 | 2 | 1 | 11 |
| `hdfc-flexi-cap` | 8 | 2 | 1 | 11 |
| `hdfc-elss` | 9 | 2 | 0 | 11 |
| `hdfc-mid-cap` | 8 | 2 | 0 | 10 |

Every atomic fact in the matrix above has a chunk. No chunk exceeds 220 tokens (MiniLM limit is 256). Each chunk text starts with the scheme name and section, e.g. `HDFC ELSS Tax Saver Fund Direct Plan Growth — Exit load: Nil`.

Excluded from retrievable chunks: all performance prose/columns, fund-manager biographies, historical exit-load entries, the "About <scheme>" blurb (reuses AMC AUM), the phone/e-mail contact block, and comparison rows naming other AMCs' funds. Phone numbers and e-mails are redacted. Statement-download remains uncovered and will use the not-found template.

## Parser notes for Phase 2

1. **Exit load: prefer the detailed section over the glossary.** Each scheme page contains a generic definition (“Exit load — a fee payable…”). The actual value appears later under the “Exit Load” section. ELSS is the trap: the glossary appears first, the real value is **Nil**.
2. **“Riskometer” is not literal.** The pages display “Very High Risk” / “rated Very High risk”. Map the risk level to the `riskometer` fact type and answer with the published label.
3. **ELSS lock-in is in the header.** The only explicit value is “ELSS • 3Y Lock-in” in the fund header. Extract it as a `lock_in` fact (“3 years”).
4. **Performance content must be excluded or tagged.** Scheme pages include “Return calculator”, “Historic returns”, “Returns and rankings”, and “Compare similar funds”; the AMC page has a wide table with 1Y/3Y/5Y/7Y/10Y return columns. Do not create retrievable chunks from these sections/columns.
5. **Benchmark lives in Fund details.** Keep the “Fund benchmark …” field; it sits near the returns content, so section-aware extraction matters.
6. **Statement download is not covered.** No page explains how to download a capital-gains statement; only tax definitions mention capital gains. The assistant must use the not-found template with the AMC link.
7. **Preserve published values.** Keep `₹`, commas, `%`, and phrases like “1% if redeemed within 1 year” verbatim.
8. **AMC table is not a scheme source.** The overview page’s scheme table does not reliably include all four target schemes (Large Cap and Mid Cap were absent in the extracted text). Use the AMC page only for AMC-level facts.

## Known gaps

- Statement-download guidance is unavailable in the frozen corpus (expected; handled by not-found).
- The word “riskometer” is absent; only the risk level is published.
- ELSS exit load is “Nil” rather than a percentage.

## Source URLs

1. https://groww.in/mutual-funds/amc/hdfc-mutual-funds
2. https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth
3. https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth
4. https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth
5. https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth
