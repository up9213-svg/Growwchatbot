const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '..');
const dataPath = path.join(root, 'data', 'groww_reviews_last_12_weeks.csv');
const out = path.join(root, 'outputs');
fs.mkdirSync(out, { recursive: true });

function parseCsv(text) {
  const rows = [];
  let i = 0;
  const headers = [];
  function readField() {
    if (text[i] === '"') {
      i++; let s = '';
      while (i < text.length) {
        if (text[i] === '"' && text[i+1] === '"') { s += '"'; i += 2; }
        else if (text[i] === '"') { i++; break; }
        else { s += text[i++]; }
      }
      return s;
    }
    let s = '';
    while (i < text.length && text[i] !== ',' && text[i] !== '\n' && text[i] !== '\r') s += text[i++];
    return s;
  }
  while (i < text.length && text[i] !== '\n') { headers.push(readField().trim()); if (text[i] === ',') i++; else break; }
  if (text[i] === '\r') i++; if (text[i] === '\n') i++;
  while (i < text.length) {
    if (text[i] === '\r' || text[i] === '\n') { i++; continue; }
    const row = {};
    for (let h = 0; h < headers.length; h++) { row[headers[h]] = readField(); if (text[i] === ',') i++; else break; }
    if (text[i] === '\r') i++; if (text[i] === '\n') i++;
    if (Object.keys(row).length && row.review_id) rows.push(row);
  }
  return rows;
}

const THEME_RULES = {
  'Fee/charge confusion (exit load)': ['exit load','expense ratio','charged','deduction','fee','fees','charges','direct plan','lock-in'],
  'Payments and refund reliability': ['payment','upi','debited','refund','pending','allotted','failed','processing'],
  'Statements and tax report discoverability': ['statement','capital gains','tax report','tax filing','download','export','proof','reports'],
  'App performance and stability': ['crash','crashed','slow','froze','refresh','timeout','login'],
  'Support responsiveness': ['support','ticket','reply','response','chatbot','helpful','reachable'],
};
function themesFor(text) {
  const t = (text||'').toLowerCase();
  const matched = Object.entries(THEME_RULES).filter(([_,kws])=>kws.some(k=>t.includes(k))).map(([name])=>name);
  return matched.length ? matched : ['Other feedback'];
}

const reviews = parseCsv(fs.readFileSync(dataPath,'utf8'));
const counts = {};
for (const r of reviews) for (const th of themesFor(r.review_text)) counts[th]=(counts[th]||0)+1;
const ranked = Object.entries(counts).filter(([t])=>t!=='Other feedback').sort((a,b)=>b[1]-a[1]).slice(0,5);
const top3 = ranked.slice(0,3);
function pickQuotes(theme,n=3){
  const picked=[]; 
  for(const r of reviews){ if(themesFor(r.review_text).includes(theme)){ picked.push({review_id:r.review_id,date:r.date,rating:r.rating,quote:r.review_text}); if(picked.length===n) break; } } 
  return picked;
}
const quotes = pickQuotes(top3[0][0],3);
const identifiedFeeIssue = 'Users confuse exit load with expense ratio and do not expect an exit-load deduction when redeeming mutual fund units early. Reviews show surprise at lower payout, unclear pre-redemption disclosure, and misunderstanding that direct plans mean no redemption charges.';
const weeklyPulse = `# Weekly Product Pulse — Groww (Mutual Funds)
Date: 2026-06-29
Window: Last 12 weeks (2026-04-06 to 2026-06-29) | Reviews analyzed: ${reviews.length}

## Top Themes
1. **${top3[0][0]}** — ${top3[0][1]} mentions. Users report app slowdowns/crashes/timeouts that break investing and status checks.
2. **${top3[1][0]}** — ${top3[1][1]} mentions. Users are surprised by exit-load deductions during redemption and confuse exit load with expense ratio / direct-plan expectations.
3. **${top3[2][0]}** — ${top3[2][1]} mentions. Users report UPI debits with pending/failed orders, delayed refunds, and unclear payment status.

## Supporting User Quotes
- "${quotes[0].quote}" (#${quotes[0].review_id}, ${quotes[0].date}, ${quotes[0].rating}★)
- "${quotes[1].quote}" (#${quotes[1].review_id}, ${quotes[1].date}, ${quotes[1].rating}★)
- "${quotes[2].quote}" (#${quotes[2].review_id}, ${quotes[2].date}, ${quotes[2].rating}★)

## Key Observation
The strongest actionable confusion is around exit load: users do not see a clear pre-redemption estimate or a plain-language distinction between exit load (redemption-time, scheme-specific) and expense ratio (annual fund cost). This creates “surprise deduction” complaints even when the fee is valid.

## 3 Action Ideas
1. **Redemption fee preview:** On the sell screen, show exit-load %, estimated deduction, and estimated payout before confirmation (scheme-specific).
2. **Fee explainer microcopy:** Add a one-line tooltip separating “expense ratio (annual fund cost)” from “exit load (redemption charge, if applicable)”.
3. **Status + reliability fixes:** Add real-time payment/refund tracking and reduce payment-screen timeout/crash paths during market hours.
`;
const officialSources = [
  'https://www.amfiindia.com/investor-corner/knowledge-center/exit-load.html',
  'https://groww.in/blog/what-is-exit-load-in-mutual-funds',
];
const feeExplainer = {
  identified_fee_issue: identifiedFeeIssue,
  fee_name: 'Exit Load (Mutual Fund Redemption Charge)',
  last_checked: '2026-06-29',
  explanation_bullets: [
    'Exit load is a fee some mutual funds charge when you redeem (sell) units before a scheme-defined period; it is not charged by every scheme in every case.',
    'It is different from expense ratio: expense ratio is an annual fund cost reflected in NAV, while exit load is a redemption-time charge if the scheme’s exit condition applies.',
    'The amount and holding period depend on the specific scheme; always check the scheme’s exit-load terms before placing a redeem request.',
    'For example, many equity schemes charge an exit load for redemptions within a stated period (such as 1% within 1 year), but the exact rule varies by scheme.',
    'A “direct” plan means no distributor commission; it does not automatically mean zero exit load.',
    'Before redeeming, review the scheme page/factsheet for exit load and confirm the estimated payout shown in-app.'
  ],
  source_links: officialSources,
  support_snippet: 'Exit load is a scheme-specific fee that may apply when you redeem units before the scheme’s stated period. It is separate from expense ratio (an annual fund cost). Please check the scheme’s exit-load terms on the scheme page before confirming redemption. Last checked: 2026-06-29.'
};
const emailSubject = 'Weekly Product Pulse + Customer Clarification — Groww Mutual Funds (2026-06-29)';
const emailBody = `Hi Team,\n\nPlease find this week’s product pulse and a reusable customer clarification snippet.\n\n${weeklyPulse}\n---\n## Fee Explanation (Reusable Support Snippet)\nIdentified fee issue: ${identifiedFeeIssue}\n\n${feeExplainer.explanation_bullets.map(b=>`- ${b}`).join('\n')}\n\nSources:\n- ${officialSources[0]}\n- ${officialSources[1]}\nLast checked: 2026-06-29\n\nSupport snippet:\n${feeExplainer.support_snippet}\n\nThanks,\nProduct Ops / Support Insights Workflow\n`;
const notesEntry = { date:'2026-06-29', top_themes: top3.map(([theme,mentions])=>({theme,mentions})), weekly_pulse: weeklyPulse, identified_fee_issue: identifiedFeeIssue, explanation_bullets: feeExplainer.explanation_bullets, source_links: feeExplainer.source_links };
fs.writeFileSync(path.join(out,'weekly_product_pulse.md'), weeklyPulse);
fs.writeFileSync(path.join(out,'fee_explainer.json'), JSON.stringify(feeExplainer,null,2));
fs.writeFileSync(path.join(out,'email_draft.txt'), `Subject: ${emailSubject}\n\n${emailBody}`);
fs.writeFileSync(path.join(out,'notes_entry.json'), JSON.stringify(notesEntry,null,2));
fs.writeFileSync(path.join(out,'analysis_summary.json'), JSON.stringify({reviews_analyzed:reviews.length,window:'2026-04-06 to 2026-06-29',top_themes:ranked.map(([theme,mentions])=>({theme,mentions})),top_3_quotes:quotes,identified_fee_issue:identifiedFeeIssue},null,2));
console.log(JSON.stringify({reviews:reviews.length,top3,quoteIds:quotes.map(q=>q.review_id)},null,2));
