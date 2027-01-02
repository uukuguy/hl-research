/* The film renders numeric data and runs the same detector as the browser edition. */
const reel=(()=>{
  const movie=document.createElement('canvas'),W=1920,H=1080;
  movie.width=W;movie.height=H;
  const c=movie.getContext('2d',{alpha:false}), night='#060d16', white='#eff6ff', amber='#ffb26b',
    blue='#79dfe8', gray='#a4b9d3', violet='#b7b3ff', line='#263848', red='#ffa284';
  const clamp=x=>Math.max(0,Math.min(1,x)),ease=x=>{x=clamp(x);return x*x*(3-2*x)};
  let sky,scores;
  const label=(s,x,y,sz=30,col=white,w=450,align='left',mono=false)=>{
    c.font=w+' '+sz+'px '+(mono?'"Liberation Mono",monospace':'"Noto Sans CJK SC",sans-serif');
    c.textBaseline='middle';c.textAlign=align;c.fillStyle=col;c.fillText(s,x,y);
  };
  function rule(x,y,w,h,col){c.fillStyle=col;c.fillRect(x,y,w,h)}
  function dot(x,y,r,col){c.fillStyle=col;c.beginPath();c.arc(x,y,r,0,2*Math.PI);c.fill()}
  function alpha(k,fn){c.save();c.globalAlpha*=clamp(k);fn();c.restore()}
  function load(key){
    const raw=new Float32Array(decode64(cases[find(key)].f32).buffer);
    return [raw.subarray(0,N*2),raw.subarray(N*2,N*4),raw.subarray(N*4)];
  }
  const first=load('GW150914'),loud=load('GW250114'),glitch=load('GW191204_171526');
  const direct=engine(decode64(DATA.wasm.relative)), repair=engine(decode64(DATA.wasm.joint));
  const preds=first.map(direct),oldLoud=direct(loud[1]),newLoud=repair(loud[1]);
  const shape=modelShape(preds[1].k,'relative');
  const image=spectrum(first[1],4.25,1.2,1700,420);
  const cleanChirp=synth(shape), rawNoise=observed(first[1],4.25,1.2);
  const original=engine(decode64(DATA.wasm.chirp)),v3=engine(decode64(DATA.wasm.stable));
  const problem=glitch.map(original), fixed=glitch.map(v3);
  const pts=Array.from({length:164},(_,i)=>[((i*193727)%15237)/15237*W,((i*33937)%73633)/73633*H,i%5*.22+.6]);
  async function init(src,measure){
    scores=measure;
    sky=new Image();sky.src=src;await sky.decode();
    await document.fonts.ready;
    return [preds[1].time,oldLoud.time,newLoud.time];
  }
  function portrait(t){
    c.drawImage(sky,465,140,1580,532);
    const left=c.createLinearGradient(430,0,935,0);left.addColorStop(0,night);left.addColorStop(1,'#060d1600');rule(430,105,505,580,left);
    const top=c.createLinearGradient(0,95,0,725);
    for(const [p,z] of [[0,night],[.08,night],[.32,'#060d1600'],[.65,'#060d1600'],[.935,night],[1,night]])top.addColorStop(p,z);
    rule(432,95,1600,630,top);
    for(const [x,y,r] of pts) if(x>850&&y<645&&Math.abs(y-420)>148)
      alpha(.47+.41*Math.sin(.9*t+x),()=>dot(x,y,r,'#bcdffc'));
    label('双黑洞示意图',1812,654,22,gray,400,'right');
  }
  function title(s,sub){
    label(s,108,195,67,white,700);
    label(sub,111,284,34,gray,400);
  }
  function caption(s,y=921){label(s,110,y,39,white,500)}
  function progress(t,n){
    label('HL    /    RESEARCH      +      NN  →  CODE',108,69,26,amber,600,'left',true);
    label('01　听见黑洞',1812,70,27,gray,500,'right');
    rule(108,111,1704,1.5,line);
    rule(108,1000,1704,2,line);rule(108,1000,1704*t/64,3,amber);
    label('GWOSC   /   LIGO H1 + L1     ·     CC BY 4.0',108,1038,22,gray,400,'left',true);
    label('0'+n+' / 08',1812,1038,23,gray,500,'right',true);
  }
  function trace(y,x,w,h,array,hi,ink=amber){
    c.save();c.beginPath();c.rect(x,y,w,h);c.clip();
    c.lineWidth=2;c.strokeStyle=ink;c.beginPath();
    for(let i=0;i<array.length;i++){
      const q=x+w*i/array.length,r=y+h*(1-array[i]/hi);
      if(i===0)c.moveTo(q,r);else c.lineTo(q,r);
    }c.stroke();c.lineTo(x+w,y+h);c.lineTo(x,y+h);c.fillStyle=ink+'20';c.fill();c.restore();
  }
  function wavePair(data,x,y,w,h,scale=152){
    strokeWave(c,data,0,0,N,x,y-h*.23,w,h*.44,blue,scale);
    strokeWave(c,data,N,0,N,x,y+h*.23,w,h*.44,violet,scale);
  }
  const cuts=[0,6,15,24,32,39,49,59,64];
  function render(t){
    const scene=cuts.findIndex(x=>x>t)-1,dt=t-cuts[scene],remain=cuts[scene+1]-t;
    c.fillStyle=night;c.fillRect(0,0,W,H);
    c.save();c.globalAlpha=(scene===0?1:ease((dt+.12)/.43))*ease(remain/.36);
    if(scene===0){
      portrait(t);
      label('HEURISTIC LEARNING　 /　01',110,259,31,amber,500);
      label('听见黑洞',97,413,136,white,700);
      label('在噪声里寻找双黑洞合并的瞬间',110,570,41,white,400);
      const r=ease(dt/4.7);
      c.save();c.beginPath();c.rect(100,680,1720*r,180);c.clip();
      strokeWave(c,first[1],0,0,N,110,759,1700,148,blue,158);
      c.restore();
      alpha(ease((dt-.6)/1.5),()=>caption('从网络的反应中学到的规则，能找到新的引力波吗？'));
    }else if(scene===1){
      title('三段里，哪一段藏着信号？','每段 8 秒。程序只看两座探测站的波形，拿不到事件时刻。');
      const x=248,w=1330,scan=clamp((dt-.35)/5.95),expose=ease((dt-5.95)/.48);
      for(let i=0;i<3;i++){
        const y=420+i*171,k=i===1;
        rule(110,y-72,1697,144,k&&expose>.5?'#1b2226':'#0d1927');
        label('ABC'[i],166,y,58,k&&expose>.5?amber:white,600,'left',true);
        wavePair(first[i],x,y,w,139,174);
        rule(x+w*scan,y-64,3,128,amber);
        alpha(expose,()=>label(num(preds[i].score),1752,y,42,k?amber:gray,600,'right',true));
      }
      alpha(1-expose,()=>caption('青色是汉福德，紫色是利文斯顿。'));
      alpha(expose,()=>caption('代码选了 B 段。峰值在 4.995 秒，与目录相差 19 毫秒。'));
    }else if(scene===2){
      title('程序怎样学到这种声音？','给有 635,318 个参数的卷积网络输入白噪声，再改变人工波形的频率走势。');
      label('17,280',107,450,103,amber,600,'left',true);
      label('次受控扰动',110,551,37,gray,500);
      label('24 条曲线',108,701,58,white,600);
      label('三种指数，33 个频带常量',110,786,31,gray);
      const x=787,y=393,dx=42,dy=24;
      for(let a=0;a<24;a++){
        const k=clamp((dt-a*.115)/.45);
        for(let j=0;j<18;j++){
          const row=17-j, idx=row<9?row:row+6;
          const s=clamp((scores[a][idx]+1)/32),v=(.15+.85*s);
          const color='rgb('+Math.round(11+232*v*v)+','+Math.round(32+148*v)+','+Math.round(54+42*v)+')';
          alpha(k,()=>rule(x+a*dx,y+j*dy,dx-4,dy-3,color));
        }
        alpha(ease((dt-3-a*.052)/.35),()=>{
          const j=a<6?0:a<12?1:2;
          c.lineWidth=3;c.strokeStyle=white;c.strokeRect(x+a*dx+2,y+j*dy+2,dx-8,dy-7);
        });
      }
      label('升频',x-24,y+25,27,amber,500,'right');label('降频',x-24,y+397,27,gray,500,'right');
      rule(x-6,y+215,24*dx+7,2,white);
      label('网络响应变化　·　颜色越亮，提升越大',x,849,25,gray);
      caption(dt<4?'让网络给曲线打分，再限制相邻曲线的突变。':'白框是程序选出的公式。部署时只留下计算规则。');
    }else if(scene===3){
      title('再听一次合并前的最后半秒','GW150914　 /　人类第一次直接探测到引力波');
      const x=120,w=1660,y=361,h=432;
      c.drawImage(image,x,y,w,h);
      const q=ease((dt-2.4)/1.95);
      c.save();c.lineWidth=5;c.strokeStyle=amber;c.shadowColor=amber;c.shadowBlur=14;c.beginPath();
      for(let f=25;f<310*q;f++){
        const s=ridge(shape,f);
        if(s<.6)c.lineTo(x+w*(preds[1].time-s-4.25)/1.2,y+h*(320-f)/300);
      }c.stroke();c.restore();
      const pos=dt<3?(dt-1.2)/1.2:(dt-4.1+.74-1.05)/1.2;
      if(pos>0 && pos<1)rule(x+w*pos,y,3,h,white);
      for(const [text,xx] of [['4.25 s',x],['4.85 s',x+w/2],['5.45 s',x+w]])
        label(text,xx,y+h+42,26,gray,400,xx===x?'left':xx>x+w/2?'right':'center',true);
      caption(dt<3.25?'先听 H1 实测信号，已经白化、带通和限幅。':'再听匹配曲线。橙线的声音由程序合成，仅用于解释。');
    }else if(scene===4){
      title('一个尖峰，骗过了初版程序','GW191204_171526　 /　单站的强干扰，把真正的双站信号盖住了。');
      const switcher=ease((dt-2.5)/1.3);
      for(let i=0;i<3;i++){
        const s0=problem[i].score,s1=fixed[i].score, score=s0*(1-switcher)+s1*switcher;
        const y=423+i*158;
        label(['A   背景','B   事件','C   背景'][i],110,y,38,i===1?white:gray,500);
        rule(355,y-30,1180,60,'#101e2b');
        rule(355,y-30,1180*Math.log1p(score)/Math.log1p(760),60,i===1?blue:i===0?amber:'#465d74');
        label(score.toFixed(2),1770,y,48,i===1?blue:i===0?amber:gray,600,'right',true);
      }
      label('峰值分数　 /　对数尺度',355,837,25,gray);
      caption(dt<2.7?'背景得了 758 分，真正的事件只有约 11 分。':'第三版屏蔽尖峰前后各 31 毫秒，选对了 B 段。');
    }else if(scene===5){
      title('但有时，真信号也很响','GW250114_082203　 /　两站都越过了门槛。原来的规则误删了合并信号。');
      const x=118,w=1672,pick=dt>4.65?newLoud:oldLoud, q=pick.time/8;
      wavePair(loud[1],x,455,w,204,245);
      const hi=pick.score*1.1;
      trace(608,x,w,145,pick.curve,hi);
      rule(x+w*4.580/8,336,3,425,blue);rule(x+q*w,336,3,425,amber);
      label('目录  4.580 s',x+w*4.580/8-12,807,28,blue,500,'right');
      label('代码  '+sec(pick.time),x+w*q+(q>.8?-10:16),807,28,amber,500,q>.8?'right':'left');
      if(dt<4.65)caption('第四版误差 2.83 秒。若两站同时增强，还该删吗？');
      else {caption('保留约 10 毫秒内的双站强信号，误差降到 17 毫秒。');label('事后修复　/　待新数据验证',1800,918,27,amber,500,'right')}
    }else if(scene===6){
      title('拿掉网络，保留了多少？','两批更晚的观测，共 145 组真实事件。背景片段共 290 段。');
      const q=ease((dt-.2)/2.3),x=530;
      label('选段且定位',x,372,30,gray);label('正确报警',1485,372,30,gray,500,'right');label('背景误报',1778,372,30,gray,500,'right');
      const models=[['卷积神经网络',110,75,5,gray],['提炼代码 · 第四版',118,106,13,amber],['无教师物理程序',126,112,8,blue]];
      models.forEach(([name,n,hit,fp,col],i)=>{
        const y=473+140*i;label(name,110,y,37,white,500);
        rule(x,y-26,555,52,'#142331');rule(x,y-26,555*q*n/145,52,col);
        label(String(Math.round(q*n)),1220,y,51,col,600,'right',true);
        label(String(hit),1485,y,49,white,500,'right',true);label(String(fp),1778,y,49,white,500,'right',true);
      });
      caption(dt<4.7?'代码找对了 118 组。报警命中增加，误报也增加。':'纯物理程序更强。哪些知识必须向神经网络学？');
      label('各自采用 O3b 背景定标',1804,922,24,gray,400,'right');
    }else{
      portrait(t);
      label('第四版  /  单 CPU 线程',110,266,29,amber,600);
      label('482 → 31 ms',104,425,98,white,700,'left',true);
      label('白化与三段推理，开发集热运行中位数',110,552,33,gray);
      label('下一集　/　两张照片，一把尺',108,813,58,white,700);
      label('从双目图像恢复真实的距离。',110,914,34,gray);
    }
    c.restore();progress(t,scene+1);
    return movie;
  }
  function samples(){
    const snippets=[[.7,synth(shape),.6],[6.35,observed(first[1],0,6),.31],[16,synth(modelShape(0,'relative')),.35],
      [25.2,rawNoise,.45],[28.1,cleanChirp,.68],[33,observed(glitch[0],2.6,1.4),.29],
      [40.8,observed(loud[1],3.65,1.42),.37],[44.4,synth(modelShape(newLoud.k,'relative')),.57],
      [59.6,synth(shape),.5]];
    return snippets.map(([t,a,g])=>[t,Array.from(a),g]);
  }
  return {init,render,samples};
})();
