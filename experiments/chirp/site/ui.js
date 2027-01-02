const DATA=JSON.parse(document.getElementById('payload').textContent);
const $=id=>document.getElementById(id);
const cases=DATA.examples, compiled=new Map();
let row, clips, order, chosen, points, waves, elapsed, marker=null;
let flip=false,spike=false,zoom=false,blind=false,story=0,reveal=false;
const method=()=>$('variant').value, names='ABC', sec=t=>t.toFixed(3)+' s', num=x=>x.toFixed(2);
function tab(name){
  stopAudio();
  document.querySelectorAll('main>.tab').forEach(el=>el.hidden=el.id!==name);
  document.querySelectorAll('nav button').forEach(el=>el.classList.toggle('active',el.dataset.tab===name));
  if(name==='lab')render();
  window.scrollTo({top:0,behavior:'instant'});
}
for(const btn of document.querySelectorAll('nav button'))btn.onclick=()=>tab(btn.dataset.tab);
$('next').onclick=()=>tab('evidence');
for(const [i,r] of cases.entries())$('event').add(new Option(r.title+'　·　'+r.id.split('-')[0],i));
const find=key=>cases.findIndex(x=>x.id.startsWith(key));
function change(i,variant='relative',key=1){
  $('event').value=String(i);$('variant').value=variant;
  row=cases[i];flip=spike=blind=zoom=reveal=false;story=0;marker=null;zoom=(i===0);
  let raw=new Float32Array(decode64(row.f32).buffer);
  clips=[0,1,2].map(j=>raw.subarray(j*N*2,(j+1)*N*2));
  order=row.order.slice();chosen=key;compute();
}
function compute(){
  stopAudio();
  let id=method();
  if(!compiled.has(id))compiled.set(id,engine(decode64(DATA.wasm[id])));
  waves=clips.map(x=>transform(x,flip,spike));
  const t0=performance.now();
  points=waves.map(compiled.get(id));
  elapsed=performance.now()-t0;
  render();
}
function winner(){
  return points.reduce((best,x,i)=>x.score>points[best].score?i:best,0);
}
function letter(idx){return names[order.indexOf(idx)]}
const line=(k,v)=>'<div class="line"><span>'+k+'</span><b>'+v+'</b></div>';
const table=(columns,rows)=>'<div class="scroll"><table><thead><tr>'+columns.map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
const tr=(cols,cls='')=>'<tr class="'+cls+'">'+cols.map(x=>'<td>'+x+'</td>').join('')+'</tr>';
function range(){
  if(!zoom)return [0,8];
  return [Math.max(0,Math.min(6.8,(marker??points[chosen].time)-.74)),1.2];
}
function render(){
  if($('lab').hidden || !points)return;
  const id=method(), level=DATA.levels[id], p=points[chosen], w=winner(), truth=flip?8-row.truth:row.truth;
  const err=Math.abs(p.time-truth), known=chosen===1, aligned=known&&err<=.2, reported=p.score>level;
  const best=points[1].score>Math.max(points[0].score,points[2].score)&&Math.abs(points[1].time-truth)<=.2;
  const manual=flip||spike, shape=modelShape(p.k,id);
  $('glitch').setAttribute('aria-pressed',spike);$('reverse').setAttribute('aria-pressed',flip);
  $('blind').textContent=blind?'退出盲选':'盲选挑战';
  $('story').textContent=story?'退出复盘':'复现一次误判';
  $('variant').disabled=blind;$('event').disabled=blind;
  $('tone').disabled=$('zoom').disabled=$('glitch').disabled=$('reverse').disabled=blind;
  $('zoom').textContent=zoom?'全段 8 秒':'放大峰值';
  $('segments').replaceChildren();
  for(const i of order){
    const btn=document.createElement('button');
    btn.className='seg'+(chosen===i?' picked':'');btn.dataset.index=i;
    btn.setAttribute('aria-pressed',chosen===i);
    btn.innerHTML='<b>'+letter(i)+'</b><span>'+(blind?'试听':(i===1?'含事件':'背景'))+'</span><canvas></canvas><strong>'+(blind?'?':num(points[i].score))+'</strong>';
    btn.onclick=()=>{stopAudio();chosen=i;marker=null;render()};
    $('segments').append(btn);
    const [ctx,width,height]=canvas2d(btn.querySelector('canvas'));
    strokeWave(ctx,waves[i],0,0,N,0,height/2,width,height*.9,chosen===i?'#f4ac66':'#6488a3',232);
  }
  renderTrace($('trace'),waves[chosen],p,shape,range(),!blind,marker);
  $('timecap').textContent=marker!==null?'光标 '+sec(marker):zoom?'局部 1.2 s':'8 s · 2048 Hz';
  const hint=$('instruction');
  hint.hidden=false;
  if(blind)hint.textContent='三段波形已混排，只有一段包含目录事件。切换 A / B / C 试听，再选出你认为有信号的那一段。';
  else if(story)hint.textContent=DATA.story[story-1];
  else if(manual)hint.textContent='干预模式　已改变输入，分数由本机重算。'+(flip?'两站数据均已倒放，目录时间按镜像位置标记。':'')+(spike?'在 H1 的 1.34 秒处加入人工尖峰。':'')+'不计入正式结果。';
  else if(id==='joint')hint.textContent='事后修复　这个版本在看过 GW250114 的失误后编写，尚无新观测期的独立验证。';
  else hint.hidden=true;
  let message='',button='查看三段的判断';
  if(blind){
    message='<h3>哪一段有信号？</h3><div class="big">'+letter(chosen)+' <small> / 3</small></div><p>分数与目录暂时隐藏。听到的声音来自经过白化、带通和限幅的 H1 数据。</p>';
    button='选 '+letter(chosen)+'，揭晓结果';
  }else{
    const title=aligned?(reported?'定位正确，已报警':'定位正确，未过线'):(known?'定位偏离目录':reported?'背景误报':'背景未报警');
    const status=aligned&&reported||!known&&!reported?'yes':aligned?'warm':'no';
    const delta=err<1?Math.round(err*1000)+' ms':sec(err);
    message='<h3 class="'+status+'">'+title+'</h3>'+line('程序峰时',sec(p.time))+
      (known?line('目录时刻',sec(truth))+line('绝对误差',delta):line('目录事件','无'))+line('峰值 / 报警线',num(p.score)+' / '+num(level));
    let desc='三选一时，程序选 '+letter(w)+' 段，'+(best?'选段和定位都正确。':w===1?'选对片段，定位超出 200 ms。':'真实事件在 '+letter(1)+' 段。');
    if(id==='joint')desc+=' 此项为事后复盘。';
    message+='<p>'+desc+'</p>';
    if(story)button=['下一步 · 屏蔽尖峰','再看一次误伤','只屏蔽单站尖峰','回到实验台'][story-1];
    else if(reveal)button='收起三段判断';
  }
  $('outcome').innerHTML=message;$('primary').textContent=button;
  $('runtime').textContent=DATA.sizes[id].toLocaleString('en-US')+' B　·　三段计算 '+elapsed.toFixed(1)+' ms';
  $('detail').hidden=!reveal||blind;
  if(reveal&&!blind){
    const ref=row.pred.cnn;
    const lines=order.map(i=>tr([letter(i)+(i===1?' · 事件':' · 背景'),sec(points[i].time),num(points[i].score),
      points[i].score>level?'报警':'未过线',manual?'输入已改动':sec(ref.times[i])+' / '+num(ref.scores[i])],i===chosen?'selected':i===w?'win':''));
    $('detail').innerHTML=table(['片段','程序峰时','得分','单段判断','CNN 历史峰时 / 分数'],lines)+
     '<p>'+row.id+'　·　'+row.epoch+'。不同方法的分数刻度各自独立。CNN 栏来自原始实验，网页只运行代码。横轴单位为秒，播放时保留 H1 的 25–330 Hz 并限幅。匹配曲线的声音是按选中公式合成的示意，不是从噪声里分离的真实波形。</p>';
  }
}
function resetManual(){story=0;reveal=false;marker=null}
$('event').onchange=()=>change(+$('event').value,method()==='joint'?'relative':method());
$('variant').onchange=()=>{resetManual();compute()};
$('glitch').onclick=()=>{spike=!spike;resetManual();compute()};
$('reverse').onclick=()=>{flip=!flip;resetManual();compute()};
$('zoom').onclick=()=>{stopAudio();zoom=!zoom;marker=null;render()};
$('reset').onclick=()=>change(0);
$('trace').onclick=e=>{
  const box=$('trace').getBoundingClientRect(), [a,b]=range();
  marker=Math.min(8,Math.max(0,a+(e.clientX-box.left-40)/(box.width-53)*b));
  render();
};
$('hear').onclick=()=>{
  const [start,dur]=range(), a=marker===null?start:Math.max(0,Math.min(6.4,marker-.4));
  playSamples(observed(waves[chosen],a,marker===null?dur:1.6),$('hear'));
};
$('tone').onclick=()=>playSamples(synth(modelShape(points[chosen].k,method())),$('tone'));
function chapter(n){
  if(n===5||n===0){change(0);return}
  change(find(n<3?'GW191204_171526':'GW250114'),['chirp','stable','relative','joint'][n-1],n===1?0:1);
  story=n;render();
}
$('story').onclick=()=>chapter(story?0:1);
$('blind').onclick=()=>{
  if(blind){change(0);return}
  const i=Math.floor(Math.random()*cases.length);
  change(i);blind=true;
  for(let n=2;n>0;n--){const j=Math.floor(Math.random()*(n+1));[order[n],order[j]]=[order[j],order[n]]}
  chosen=order[0];render();
};
$('primary').onclick=()=>{
  if(blind){
    const self=chosen;blind=false;reveal=true;render();
    const h=$('instruction');h.hidden=false;
    h.textContent='你选了 '+letter(self)+' 段，'+(self===1?'选对了。':'目录事件在 '+letter(1)+' 段。')+'程序选了 '+letter(winner())+' 段。';
  }else if(story)chapter(story+1);
  else {reveal=!reveal;render();if(reveal)$('detail').scrollIntoView({block:'nearest',behavior:'smooth'})}
};
function evidence(){
  const r=DATA.report;
  const grid=(rows,n)=>table(['方法','三选一且定位','单段正确报警','背景误报','错时报警'],
    rows.map(([k,o],i)=>tr([k,o.wins+' / '+n,o.timed_trigger+' / '+n,o.false+' / '+n*2,o.wrong_time+' / '+n],i===1?'selected':'')));
  const later=r.later.cal, t=r.first;
  $('tables').innerHTML='<h3>第二次留出　·　O4b 与 O4c，合计 145 组</h3>'+
    grid([['CNN',later.cnn],['第四版 · 相对分数',later.relative],['无教师物理程序 · 相对分数',later.relative_physics],['第三版 · 绝对分数',later.stable],['反转网络反馈',later.relative_reverse]],145)+
    '<p>同一旧观测期 O3b，各算法独立定标。代码相对 CNN 多选对 8 组，双方有分歧的 24 组中分别胜 16 与 8 组，差异不足以确认优势。第四版正确报警更多，同时多报了 8 段背景。物理程序在这里领先。</p>'+
    '<h3>第一次留出　·　O4a，75 组</h3>'+
    grid([['CNN',t.cnn],['第三版 · 屏蔽尖峰邻域',t.stable],['第二版 · 只清零',t.guard],['初版 · 绝对峰值',t.chirp]],75)+
    '<p>第四版参考过 O4a 的分数变化，不能把这一批再算成它的留出。双站保护版本参考过 GW250114 的失败，只用于复盘。</p>'+
    '<h3>在同一个 CPU 线程上</h3><p>开发集 138 段热运行，CNN 每段中位数 '+r.speed.cnn.clip.p50_ms.toFixed(1)+' ms，第四版 '+r.speed.relative.clip.p50_ms.toFixed(2)+' ms。含两路 32 秒信号白化和三段预测，分别为 '+r.speed.cnn.three_with_front.p50_ms.toFixed(1)+' ms 和 '+r.speed.relative.three_with_front.p50_ms.toFixed(1)+' ms。未计入文件解码与冷启动。此处使用原生 C，网页显示的是 Wasm 实测。</p>';
  for(const [text,url] of [['GWOSC 数据与许可','https://gwosc.org/acknowledgement/'],['MLGWSC-1 教师实现','https://github.com/gwastro/ml-mock-data-challenge-1/tree/6d5e62fdf866126cde53c10e198d8897731fb841/submissions/TPI_FSU_Jena']]){
    const a=document.createElement('a');a.href=url;a.textContent=text;a.target='_blank';a.rel='noopener';$('credits').append(a,document.createTextNode('　'));
  }
  for(const p of DATA.notice.split('\n\n')){const el=document.createElement('p');el.textContent=p;$('credits').append(el)}
  $('program').textContent=DATA.code;
}
$('copy').onclick=async()=>{
  const el=$('copyInfo');el.hidden=false;
  try{await navigator.clipboard.writeText(DATA.code);el.textContent='源码已复制。'}catch{
    const r=document.createRange();r.selectNodeContents($('program'));window.getSelection().removeAllRanges();window.getSelection().addRange(r);
    el.textContent='源码已全选，可用 Ctrl+C 或 ⌘C 复制。';
  }
};
function save(content,mime,ext){
  const url=URL.createObjectURL(new Blob([content],{type:mime})),a=document.createElement('a');
  a.href=url;a.download='HL-Chirp.'+ext;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
$('saveC').onclick=()=>save(DATA.code,'text/plain','c');
$('saveWasm').onclick=()=>save(decode64(DATA.wasm.relative),'application/wasm','wasm');
let timer;
addEventListener('resize',()=>{clearTimeout(timer);timer=setTimeout(render,90)});
evidence();change(0);
