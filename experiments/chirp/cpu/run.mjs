/** Node 18+, no additional dependencies. Run from any directory. */
import {readFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const arg = process.argv.slice(2);
const root = resolve(arg[0] || join(here,'..','clips'));
const meta = JSON.parse(readFileSync(join(root,'manifest.json')));
const models = arg[1] === 'all' ? meta.variants : [arg[1] || 'relative'];
const rows = meta.records.filter(r=> !arg[2] || r.split === arg[2] || r.id === arg[2]);
assert(rows.length,'Unknown split or event');
const reports = {};
for (const method of models) {
    assert(meta.variants.includes(method), 'Unknown variant');
    const bytes = readFileSync(join(here,method+'.wasm'));
    const mod = new WebAssembly.Module(bytes);
    assert.equal(WebAssembly.Module.imports(mod).length,0);
    const instance = new WebAssembly.Instance(mod).exports;
    const input = new Float32Array(instance.memory.buffer,instance.input(),32768);
    const response = new Float32Array(instance.memory.buffer,instance.response(),4096);
    const branch = new Float32Array(instance.memory.buffer,instance.branch(),4096);
    const level = meta.levels[method];
    let maxDelta=0;
    const result={bytes:bytes.length, memory:instance.memory.buffer.byteLength};
    if (!rows.some(r=>method in r.pred)) {
        assert.equal(arg[1],'all','No sealed scores for this method on the selected split');
        continue;
    }
    for (const row of rows) {
        if (!(method in row.pred)) continue;
        assert(/^[A-Za-z0-9_-]+$/.test(row.id) && ['learn','cal','test','o4b','o4c'].includes(row.split));
        const raw = readFileSync(join(root,row.split,row.id+'.f32'));
        assert.equal(raw.length,393216);
        assert.equal(createHash('sha256').update(raw).digest('hex'),row.sha256);
        const preds = [];
        for (const k of [2,0,1]){
            input.set(new Float32Array(raw.buffer,raw.byteOffset+k*131072,32768));
            const j = instance.run();
            const s = response[j], t = (j+.5)/512;
            const ref = row.pred[method];
            const delta = Math.abs(s-ref.scores[k]);
            maxDelta = Math.max(maxDelta,delta);
            assert(delta<=1e-4*Math.max(1,Math.abs(s)),row.id+' peak score');
            assert.equal(t,ref.times[k],row.id+' peak time');
            assert.equal(branch[j],ref.branch[k],row.id+' branch');
            preds[k] = {score:s,time:t};
        }
        const [a,b,c] = preds;
        const hit = Math.abs(b.time-row.truth)<=.2;
        const stats = result[row.split] ||= {n:0,localized:0,wins:0,timed_trigger:0,false:0};
        stats.n++;
        stats.localized += +hit;
        stats.wins += +(hit && b.score>Math.max(a.score,c.score));
        stats.timed_trigger += +(hit && b.score>level);
        stats.false += +(a.score>level) + +(c.score>level);
        if (rows.length===1) console.log(JSON.stringify({id:row.id,method,preds,truth:row.truth,level}));
    }
    reports[method] = {...result,maxDelta};
}
console.log(JSON.stringify(reports,null,2));
