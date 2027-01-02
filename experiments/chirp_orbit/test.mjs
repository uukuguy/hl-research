import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import {gunzipSync} from 'node:zlib';
import {Binary as B} from './binary.mjs';

const file=path=>readFileSync(new URL(path,import.meta.url));
const samples=JSON.parse(gunzipSync(file('samples.json.gz')));
const levels=samples.levels;
const engine=runInNewContext(file('../chirp/site/signal.js')+'\nengine',{WebAssembly});
const make=name=>engine(file('../chirp/cpu/'+name+'.wasm'));
const detector=make('relative'),joint=make('joint');
const original=file('../chirp/clips/learn/GW150914-v3.f32');
const bg=new Float32Array(original.buffer,original.byteOffset,32768);
const example=(patch,fn=detector)=>{
  const s={...B.defaults,...patch}, data=B.mix(s,bg);
  const r=fn(data.x);
  return {score:r.score,...B.verdict(r,s,levels.relative)};
};
test('eight two-station excerpts, first pair matches the original and all are finite',()=>{
  assert.equal(samples.examples.length,8);
  assert.deepEqual(Buffer.from(samples.examples[0].f32,'base64'),original);
  for(const {f32} of samples.examples){
    const b=Buffer.from(f32,'base64');
    assert.equal(b.length,393216);
    assert.ok(new Float32Array(b.buffer,b.byteOffset,3*32768).every(Number.isFinite));
  }
});
test('the analytic chirp phase derivative matches the gravitational-wave frequency',()=>{
  for(const a of [12,36,55])for(const b of [10,24,50])for(const r of [8,12,16]){
    const s={...B.defaults,a,b,r},p=B.model(s);
    const t=p.dur*.42,h=1e-7;
    const phaseSlope=(p.coords(t+h).phase-p.coords(t-h).phase)/(2*h);
    assert.ok(Math.abs(phaseSlope/Math.PI-p.coords(t).f)<.0001);
    assert.ok(p.f1>p.f0&&p.dur>0&&p.dur+.65<7.25);
    assert.equal(p.coords(p.dur+1).R,6);
    assert.ok(Math.abs((p.coords(p.dur).phase-s.angle)/(2*Math.PI)-p.cycles)<1e-9);
  }
});
test('full slider range, both channels obey their joint amplitude budget, original background unchanged',()=>{
  const saved=bg.slice();
  for(const a of [12,55])for(const b of [10,50])for(const r of [8,16])for(const delay of [-9,9])for(const strength of [0,4,84]){
    const s={...B.defaults,a,b,r,delay,strength},p=B.model(s);
    for(const at of [Math.max(1.2,p.dur+.65),7.25]){
      const {x,src}=B.mix({...s,at},bg);
      assert.ok(x.every(Number.isFinite));
      const power=src.reduce((out,z)=>out+z*z,0);
      assert.ok(Math.abs(Math.sqrt(power)/32-strength)<.00005);
      if(strength===0)assert.deepEqual(bg,x);
    }
  }
  assert.deepEqual(saved,bg);
  assert.throws(()=>B.mix(B.defaults,bg.slice(1)));
  assert.throws(()=>B.mix({...B.defaults,at:.01},bg));
});
test('an exact replay produces the advertised non-monotone detection boundary',()=>{
  const nominal=example({}),weak=example({r:8,strength:4}),regular=example({r:8}),loud=example({r:8,strength:55});
  const diagnostic=example({r:8,strength:55},joint);
  assert.equal(example({strength:0}).kind,'quiet');
  assert.deepEqual([nominal.kind,weak.kind,regular.kind,loud.kind,diagnostic.kind],['ok','miss','ok','miss','ok']);
  assert.ok(Math.abs(loud.score-1.38)<.01);
  assert.ok(Math.abs(diagnostic.score-7.56)<.01);
  assert.ok(Math.abs(diagnostic.delta)<.003);
  assert.equal(B.verdict({score:levels.relative,time:4.8},B.defaults,levels.relative).alarm,false)
})
