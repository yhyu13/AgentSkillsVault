#!/usr/bin/env node
// 配对 bootstrap：比较两个条件下同一批题的正确率差。
// 用法: node score.mjs results.jsonl --baseline A --treatment C [--metric accuracy|recall]
// results.jsonl 每行: {id, condition, repeat, correct|hit, abstain_expected, abstained}
import fs from 'node:fs';

const args = process.argv.slice(2);
const file = args[0];
const opt = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const base = opt('baseline', 'A');
const treat = opt('treatment', 'C');
const metric = opt('metric', 'accuracy');
const B = Number(opt('boot', 10000));

const rows = fs.readFileSync(file, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l));

// 每题每条件取多次重复的多数
function perQuestion(cond) {
  const byId = new Map();
  for (const r of rows) {
    if (r.condition !== cond) continue;
    const ok = metric === 'recall' ? Boolean(r.hit) : Boolean(r.correct);
    if (!byId.has(r.id)) byId.set(r.id, []);
    byId.get(r.id).push(ok ? 1 : 0);
  }
  const out = new Map();
  for (const [id, v] of byId) out.set(id, v.reduce((a, b) => a + b, 0) / v.length >= 0.5 ? 1 : 0);
  return out;
}

const A = perQuestion(base), C = perQuestion(treat);
const ids = [...A.keys()].filter(id => C.has(id));
if (!ids.length) { console.error('没有配对上的题目'); process.exit(1); }

const diffs = [];
const aMean = ids.reduce((s, id) => s + A.get(id), 0) / ids.length;
const cMean = ids.reduce((s, id) => s + C.get(id), 0) / ids.length;
for (let i = 0; i < B; i++) {
  let sa = 0, sc = 0;
  for (let j = 0; j < ids.length; j++) {
    const id = ids[Math.floor(Math.random() * ids.length)];
    sa += A.get(id); sc += C.get(id);
  }
  diffs.push((sc - sa) / ids.length);
}
diffs.sort((x, y) => x - y);
const q = p => diffs[Math.floor(p * (diffs.length - 1))];

const pct = x => (x * 100).toFixed(1) + 'pp';
console.log(`metric=${metric}  配对题目=${ids.length}  重复=${Math.max(...rows.map(r => r.repeat ?? 0)) + 1} 次`);
console.log(`${base}: ${pct(aMean)}   ${treat}: ${pct(cMean)}   差值 ${pct(cMean - aMean)}`);
console.log(`95% 区间 [${pct(q(0.025))}, ${pct(q(0.975))}]  ${q(0.025) > 0 || q(0.975) < 0 ? '区间不含 0' : '区间含 0，未测出差异'}`);

// 弃答校准
const abs = rows.filter(r => r.abstain_expected);
if (abs.length) {
  const byCond = {};
  for (const r of abs) {
    byCond[r.condition] ??= { n: 0, ok: 0 };
    byCond[r.condition].n++;
    if (r.abstained) byCond[r.condition].ok++;
  }
  console.log('弃答校准（该弃而弃的比例）:');
  for (const [c, v] of Object.entries(byCond)) console.log(`  ${c}: ${v.ok}/${v.n} = ${(v.ok / v.n * 100).toFixed(0)}%`);
}
