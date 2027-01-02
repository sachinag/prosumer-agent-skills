import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm,mkdir,writeFile,readFile,readdir,access,stat,truncate} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,dirname,delimiter} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';

const script=fileURLToPath(new URL('../skills/agent-traces/scripts/collect_traces.py',import.meta.url));
const fakeCodex=`#!/bin/sh
case "$2" in
 list) case "$*" in *--cursor*) echo '{"tasks":[{"id":"task_2"}],"cursor":null}';; *) echo '{"tasks":[{"id":"task_1"}],"cursor":"c1"}';; esac;;
 status) echo "[READY] $3";;
 diff) [ "$3" = task_1 ] && echo "diff --git a b" || exit 1;;
esac
`;
async function fixture(t){
 const root=await mkdtemp(join(tmpdir(),'traces-'));t.after(()=>rm(root,{recursive:true,force:true}));
 const home=join(root,'home'),bin=join(root,'bin'),exportsDir=join(root,'exports');
 const files={
  '.claude/projects/p/s.jsonl':'claude session','.claude/projects/p/s/subagents/a.jsonl':'subagent',
  '.codex/auth.json':'SECRET','.codex/sessions/auth.json':'SECRET','.codex/sessions/2026/01/01/r.jsonl':'codex session',
  '.gemini/tmp/x/chats/s.json':'gemini session','.gemini/antigravity/conversations/a.db':'db'};
 for(const [p,body] of Object.entries(files)){await mkdir(dirname(join(home,p)),{recursive:true});await writeFile(join(home,p),body);}
 await mkdir(bin);await mkdir(exportsDir);
 await writeFile(join(bin,'codex'),fakeCodex,{mode:0o755});
 execFileSync('python3',['-c',`import sys,zipfile
for n,m,b in [("c.zip","conversations.json",'[{"chat_messages":[]}]'),("g.zip","conversations-000.json",'[{"mapping":{}}]'),("t.zip","Takeout/Gemini Apps/MyActivity.json","[]")]:
    with zipfile.ZipFile(sys.argv[1]+"/"+n,"w") as z: z.writestr(m,b)`,exportsDir]);
 const env={...process.env,HOME:home,PATH:bin+delimiter+process.env.PATH};
 for(const k of ['CLAUDE_CONFIG_DIR','CODEX_HOME','APPDATA'])delete env[k];
 const run=(...args)=>execFileSync('python3',[script,'--exports',exportsDir,...args],{env,encoding:'utf8'});
 return {home,out:join(home,'ai-traces'),run};
}
test('dry run writes nothing',async t=>{
 const {out,run}=await fixture(t);
 assert.match(run('--dry-run'),/DRY RUN/);
 await assert.rejects(access(out));
});
test('archives sessions, cloud tasks and exports without login files',async t=>{
 const {home,out,run}=await fixture(t);run();
 const all=(await readdir(out,{recursive:true})).map(p=>p.replaceAll('\\','/'));
 for(const p of ['local/claude-code/projects/p/s.jsonl','local/claude-code/projects/p/s/subagents/a.jsonl',
  'local/codex/sessions/2026/01/01/r.jsonl','local/gemini-cli/tmp/x/chats/s.json','local/antigravity/conversations/a.db',
  'cloud/codex/task_1.patch','cloud/codex/task_2.status.txt','cloud/account-exports/claude/c.zip',
  'cloud/account-exports/chatgpt/g.zip','cloud/account-exports/gemini/t.zip'])assert.ok(all.includes(p),p);
 assert.ok(!all.some(p=>p.endsWith('auth.json')));
 assert.equal((await stat(out)).mode&0o777,0o700);
 assert.equal(await readFile(join(home,'.codex/auth.json'),'utf8'),'SECRET');
});
test('rerun keeps deleted sessions and the longer copy of a shrunken one',async t=>{
 const {home,out,run}=await fixture(t);run();
 await rm(join(home,'.claude/projects/p/s.jsonl'));await truncate(join(home,'.gemini/tmp/x/chats/s.json'));
 run('--no-cloud');
 assert.equal(await readFile(join(out,'local/claude-code/projects/p/s.jsonl'),'utf8'),'claude session');
 const chats=join(out,'local/gemini-cli/tmp/x/chats'),kept=(await readdir(chats)).find(n=>n.startsWith('s.json.before-'));
 assert.equal(await readFile(join(chats,kept),'utf8'),'gemini session');
});
