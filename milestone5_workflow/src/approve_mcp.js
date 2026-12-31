const fs = require('fs');
const path = require('path');
const readline = require('readline');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'outputs');

function readJson(name){ return JSON.parse(fs.readFileSync(path.join(out,name),'utf8')); }

async function ask(q){
  const rl = readline.createInterface({input: process.stdin, output: process.stdout});
  return await new Promise(resolve => rl.question(q, ans => { rl.close(); resolve(ans.trim()); }));
}

(async () => {
  const notes = readJson('notes_entry.json');
  const email = fs.readFileSync(path.join(out,'email_draft.txt'),'utf8');
  console.log('=== MCP ACTION PREVIEW (APPROVAL REQUIRED) ===');
  console.log('Action 1: Append to Notes/Doc -> outputs/notes_doc.md');
  console.log('Action 2: Create Email Draft -> outputs/email_draft_created.txt');
  console.log('');
  console.log('Date:', notes.date);
  console.log('Top themes:', notes.top_themes.map(t=>`${t.theme} (${t.mentions})`).join('; '));
  console.log('Identified fee issue:', notes.identified_fee_issue);
  console.log('Sources:', notes.source_links.join(' | '));
  console.log('');
  const ans = await ask('Approve these MCP actions? Type YES to proceed: ');
  if (ans !== 'YES') {
    const log = {approved:false, at:new Date().toISOString(), reason:'User did not type YES', actions:[]};
    fs.writeFileSync(path.join(out,'mcp_action_log.json'), JSON.stringify(log,null,2));
    console.log('Not approved. No actions taken. Log written to outputs/mcp_action_log.json');
    process.exit(0);
  }
  const stamp = new Date().toISOString();
  const docPath = path.join(out,'notes_doc.md');
  const entry = `\n\n---\n## Entry appended ${stamp}\n\n` +
    `- Date: ${notes.date}\n` +
    `- Top themes: ${notes.top_themes.map(t=>`${t.theme} (${t.mentions})`).join('; ')}\n` +
    `- Identified fee issue: ${notes.identified_fee_issue}\n` +
    `- Source links: ${notes.source_links.join(', ')}\n\n` +
    `### Weekly pulse\n\n${notes.weekly_pulse}\n\n` +
    `### Explanation bullets\n\n${notes.explanation_bullets.map(b=>`- ${b}`).join('\n')}\n`;
  if (!fs.existsSync(docPath)) {
    fs.writeFileSync(docPath, '# Groww Product Insights Notes (Simulated Doc)\n\nThis document is the simulated MCP destination for approved workflow outputs.\n');
  }
  fs.appendFileSync(docPath, entry, 'utf8');
  fs.writeFileSync(path.join(out,'email_draft_created.txt'), email, 'utf8');
  const log = {approved:true, at:stamp, actions:[
    {type:'append_to_notes_doc', target:'outputs/notes_doc.md', status:'success'},
    {type:'create_email_draft', target:'outputs/email_draft_created.txt', status:'success', note:'Draft created locally; not sent.'}
  ]};
  fs.writeFileSync(path.join(out,'mcp_action_log.json'), JSON.stringify(log,null,2));
  console.log('Approved. MCP actions completed.');
  console.log('- Appended:', docPath);
  console.log('- Email draft created:', path.join(out,'email_draft_created.txt'));
  console.log('- Log:', path.join(out,'mcp_action_log.json'));
})().catch(e=>{ console.error(e); process.exit(1); });
