// The two original detectors consume the same input. The second one is a
// post-hoc diagnostic, never silently substituted for the frozen detector.
;(()=>{
const scene=binaryScene($('pair')),charts=orbitCharts(), backgrounds=new Map();
const fields=['a','b','r','angle','strength','at','delay'];
const {clamp,model,mix,verdict,defaults}=Binary;
const rad=Math.PI/180, fmt=(n,d=1)=>n.toFixed(d);
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
let settings={...defaults},variant='relative',result,measure,status,position=0,playing=false;
let animationId,updateId,sweepId,sweepData=[],lastTime,scanning=false;
const labels={ok:'已找到合并',miss:'信号漏报',far:'报警时间偏离',false:'背景误报',quiet:'背景未报警'};
function bg(){
  const i=settings.noise;
  if(!backgrounds.has(i))backgrounds.set(i,new Float32Array(decode64(cases[i].f32).buffer,0,2*N));
  return backgrounds.get(i);
}
function machine(){
  if(!compiled.has(variant))compiled.set(variant,engine(decode64(DATA.wasm[variant])));
  return compiled.get(variant);
}
const threshold=()=>DATA.levels[variant];
function readings(){
  const p=measure.p;
  $('orbitMass').textContent=p.m+' M☉';
  $('orbitKm').textContent=Math.round(p.km).toLocaleString('en-US')+' km';
  $('orbitSec').textContent=fmt(p.dur,3)+' s';
  $('orbitBand').textContent=Math.round(p.f0)+' → '+Math.round(p.f1)+' Hz';
  $('oJoint').setAttribute('aria-pressed',variant==='joint');
  $('oGlitch').setAttribute('aria-pressed',settings.glitch);
  $('orbitMachine').textContent=(variant==='joint'?'双站保护 · 事后修订':'第四版')+' / '+DATA.sizes[variant].toLocaleString('en-US')+' B';
  $('chirpAudio').disabled=!settings.strength;
  let v=$('orbitVerdict');
  const error=status.delta===null?'':Math.round(Math.abs(status.delta)*1000)+' ms';
  v.textContent=labels[status.kind]+(status.kind==='ok'?'　误差 '+error:'');
  v.dataset.kind=status.kind;
  $('orbitScore').textContent=num(result.score)+' / '+num(threshold());
  $('orbitMoment').textContent=sec(result.time)+' / '+(settings.strength?fmt(settings.at,2)+' s':'未注入');
  let why={
    ok:'峰值超过报警线，候选时刻在注入点前后 200 ms 内。',
    miss:settings.strength>=36?'信号很强，却没有过线。越线样本周围的信号也可能一起被屏蔽。':'峰值未过线，试着加大强度，或改变背景。',
    far:'偏离 '+error+'。强度过线，峰值却落在别处。',
    false:'没有注入信号，仍有峰值过线。',
    quiet:'没有注入信号，也没有峰值过线。'
  }[status.kind];
  if(variant==='joint')why+=' 双站保护未独立验证。';
  $('orbitWhy').textContent=why;
}
function updateFields(){
  const p=model(settings);
  const low=Math.max(1.2,Math.ceil((p.dur+.64)*100)/100);
  settings.at=clamp(settings.at,low,7.25);
  $('oat').min=low;
  const text={a:settings.a+' M☉',b:settings.b+' M☉',r:fmt(settings.r)+' GM/c²',angle:fmt(settings.angle/rad)+'°',
    strength:settings.strength,delay:(settings.delay>0?'+':'')+settings.delay+' ms',at:fmt(settings.at,2)+' s'};
  for(const k of fields){
    const node=$('o'+k);
    node.value=k==='angle'?settings.angle/rad:settings[k];
    const v=document.querySelector('output[for="o'+k+'"]');
    v.textContent=text[k];node.setAttribute('aria-valuetext',text[k]);
  }
  $('onoise').value=settings.noise;
}
function draw(){
  if($('orbit').hidden||!measure)return;
  const data=scene.frame(settings,measure.p,position,!reduce.matches);
  if(!data)return;
  const {f,t,dive,after}=data;
  $('orbitHz').textContent=Math.round(after?measure.p.hzRing:f)+' Hz';
  $('orbitState').textContent=after?'余振示意':dive?'合并示意':'距轨道末端 '+fmt(measure.p.dur-t,3)+' s';
  $('orbitTime').value=Math.round(position*1000);
  $('orbitTip').textContent=position===0?'↔　拖动黑洞，改变初始轨道':position===1?'已合并　/　拖动进度条回看':after?'振幅逐渐衰减':dive?'合并过渡示意':'双星靠近，频率上升';
  $('merge').textContent=playing?'Ⅱ　暂停':position===1?'↻　重新合并':position>0?'▶　继续':'▶　让它们合并';
  charts.trace(measure,result,settings,threshold(),status,position>0?measure.start+t+after*measure.p.tail:null);
}
function plot(){charts.sweep(sweepData,settings,threshold(),result.score)}
function run(){
  updateId=null;
  if($('orbit').hidden)return;
  measure=mix(settings,bg());const predict=machine();
  const then=performance.now();result=predict(measure.x);
  $('orbitLatency').textContent=fmt(performance.now()-then)+' ms';
  status=verdict(result,settings,threshold());
  readings();draw();plot();
}
function pause(){
  playing=false;cancelAnimationFrame(animationId);lastTime=null;
}
function progress(time){
  if(!playing)return;
  const milliseconds=clamp(7700+measure.p.cycles*140,8200,18000);
  if(lastTime!=null)position=Math.min(1,position+Math.min(time-lastTime,100)/milliseconds);
  lastTime=time;
  if(position>=1)pause();
  draw();if(playing)animationId=requestAnimationFrame(progress);
}
function stopSweep(clear){
  scanning=false;cancelAnimationFrame(sweepId);
  $('sweepGo').textContent='扫描 43 档强度';
  if(clear){sweepData=[];$('sweepInfo').textContent='每一档都重新运行检测器'}
}
function adjust(reset=true,clear=true){
  stopAudio();
  if(reset){pause();position=0}
  if(clear)stopSweep(true);
  updateFields();
  if(!updateId)updateId=requestAnimationFrame(run);
}
for(const [i,c] of cases.entries())$('onoise').add(new Option(c.id.split('-')[0]+' · 前段',i));
$('onoise').onchange=e=>{settings.noise=+e.target.value;adjust(false)};
$('oGlitch').onclick=()=>{settings.glitch=!settings.glitch;adjust(false)};
$('oJoint').onclick=()=>{variant=variant==='relative'?'joint':'relative';adjust(false)};
$('orbitClear').onclick=()=>{settings={...defaults};variant='relative';adjust()};
for(const k of fields){
  $('o'+k).oninput=e=>{
    settings[k]=+e.target.value*(k==='angle'?rad:1);
    adjust(!['at','delay','strength'].includes(k),k!=='strength');
  };
}
$('merge').onclick=()=>{
  if(playing)pause();
  else{
    if(position===1)position=0;
    playing=true;animationId=requestAnimationFrame(progress);
  }
  draw();
};
$('orbitStart').onclick=()=>{pause();position=0;draw()};
$('orbitTime').oninput=e=>{pause();position=+e.target.value/1000;draw()};
function draggable(el,fn){
  let id=null,which;
  el.addEventListener('pointerdown',e=>{
    if(id!==null||e.button!==0)return;
    id=e.pointerId;el.setPointerCapture(id);
    which=fn(e);
  });
  el.addEventListener('pointermove',e=>{if(e.pointerId===id)fn(e,which)});
  el.addEventListener('lostpointercapture',e=>{if(e.pointerId===id)id=null});
}
draggable($('pair'),(e,which)=>{
  const p=scene.polar(e,which);
  settings.angle=p.angle;settings.r=Math.round(p.r*10)/10;
  adjust();return p.which;
});
draggable($('orbitScope'),e=>{
  settings.at=Math.round(charts.param(e,'orbitScope')*800)/100;adjust(false);
});
draggable($('sweepPlot'),e=>{
  settings.strength=2*Math.min(42,Math.floor(charts.param(e,'sweepPlot')*43));
  adjust(false,false);
});
$('chirpAudio').onclick=()=>{
  const {start,src,at,p}=measure;
  // Add silence at either end to avoid the Web Audio anti-click envelope
  // attenuating a short merger.
  const a=Math.floor((start-.1)*FS),b=Math.ceil((at+p.tail+.13)*FS);
  playSamples(src.slice(a,b),$('chirpAudio'));
};
$('mixAudio').onclick=()=>playSamples(observed(measure.x,clamp(settings.at-1.6,0,5.8),2.2),$('mixAudio'));
document.querySelectorAll('[data-preset]').forEach(b=>b.onclick=()=>{
  const key=b.dataset.preset;
  settings={...defaults,r:8,strength:key==='weak'?4:key==='start'?19:55};
  variant=key==='safe'?'joint':'relative';adjust();
  if($('o-result').getBoundingClientRect().top<0)$('o-result').scrollIntoView({block:'center',behavior:reduce.matches?'instant':'smooth'});
});
$('sweepGo').onclick=()=>{
  if(scanning){stopSweep(false);$('sweepInfo').textContent='扫描暂停 · '+sweepData.length+' / 43';return}
  const base={...settings},background=bg(),predict=machine(),level=threshold();
  scanning=true;sweepData=[];$('sweepGo').textContent='停止扫描';
  const advance=()=>{
    if(!scanning)return;
    const s={...base,strength:sweepData.length*2};
    const out=predict(mix(s,background).x);
    sweepData.push({score:out.score,...verdict(out,s,level)});
    plot();$('sweepInfo').textContent='已计算 '+sweepData.length+' / 43';
    if(sweepData.length<43)sweepId=requestAnimationFrame(advance);
    else{
      stopSweep(false);
      $('sweepInfo').textContent='已完成 · 点击柱子重试一档';
    }
  };
  sweepId=requestAnimationFrame(advance);
};
function leave(){pause();stopSweep(scanning);stopAudio()}
$('toArchive').onclick=()=>{leave();tab('lab')};
for(const b of document.querySelectorAll('nav button')){
  b.addEventListener('click',()=>{if(b.dataset.tab==='orbit'){run()}else leave()});
}
let resizeId;
addEventListener('resize',()=>{cancelAnimationFrame(resizeId);resizeId=requestAnimationFrame(()=>{if(!$('orbit').hidden){draw();plot()}})});
document.addEventListener('visibilitychange',()=>{if(document.hidden){leave();draw()}});
updateFields();run();
})()
