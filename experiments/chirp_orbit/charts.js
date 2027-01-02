// Draw actual detector output in seconds. Both cursor handles have range-input equivalents.
function orbitCharts(){
  const f='11px ui-monospace,monospace', pale='#9db3cc',grid='#20354c';
  const line=(c,x,y,X,Y,ink,w=1)=>{
    c.strokeStyle=ink;c.lineWidth=w;c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke();
  };
  const offset=41, pad=11;
  function trace(mixed,out,settings,level,verdict,playhead){
    const [c,w,h]=canvas2d($('orbitScope')), W=w-offset-pad;
    if(W<=0)return;
    const X=t=>offset+W*t/8;
    const maxScore=Math.max(out.score,level)*1.15, Y=z=>h-19-(h*.42-16)*z/maxScore;
    c.font=f;
    for(let i=0;i<=8;i++){
      line(c,X(i),4,X(i),h-18,grid);
      c.fillStyle=pale;c.fillText(i===8?'8s':i,X(i)-4,h-3);
    }
    for(const [idx,y,label,col] of [[0,h*.18,'H1',colors.h],[1,h*.42,'L1',colors.l]]){
      c.fillStyle=col;c.fillText(label,3,y+4);
      strokeWave(c,mixed.x,idx*N,0,N,offset,y,W,h*.219,col,102);
    }
    const ring=verdict.kind==='ok'?'#97f2c0':verdict.alarm?'#ff8876':colors.gold;
    c.fillStyle=pale;c.fillText('得分',0,h*.82);c.setLineDash([4,5]);
    line(c,offset,Y(level),w-pad,Y(level),'#b8c4d9');c.setLineDash([]);
    const curve=out.curve;
    c.strokeStyle=ring;c.lineWidth=1.25;c.beginPath();
    for(let i=0;i<W;i++){
      let top=0;
      for(let j=Math.floor(i*curve.length/W);j<Math.min(curve.length,Math.ceil((i+1)*curve.length/W));j++)top=Math.max(curve[j],top);
      c.lineTo(offset+i,Y(top));
    }
    c.stroke();
    const t=X(out.time),target=X(settings.at);
    line(c,t,24,t,Y(out.score),ring);
    c.fillStyle=ring;c.beginPath();c.arc(t,Y(out.score),3.6,0,TAU);c.fill();
    if(settings.strength){
      c.fillStyle='#ffd2a119';c.fillRect(X(mixed.start),2,target-X(mixed.start),h-20);
      line(c,target,2,target,h-20,colors.gold,1.5);
      c.fillStyle=colors.gold;c.fillText('注入',Math.min(w-27,target+4),12)
    }
    if(playhead!=null)line(c,X(playhead),16,X(playhead),h-20,'#fff',1.2);
  }
  function param(e,id){
    const box=$(id).getBoundingClientRect();
    return Binary.clamp((e.clientX-box.left-offset)/(box.width-offset-pad),0,1)
  }
  function sweep(rows,settings,level,selected){
    const [c,w,h]=canvas2d($('sweepPlot')), W=w-offset-pad;
    if(W<=0)return;
    const num=43,step=W/num, X=n=>offset+(n/2+.5)*step;
    const upper=Math.max(3,level,...rows.map(d=>d.score),selected)*1.09;
    const Y=z=>h-21-(h-30)*z/upper;
    c.font=f;
    const ink={ok:'#83eac4',far:'#ff8876',false:'#ff8876',miss:'#5e7b96',quiet:'#5e7b96'};
    for(let j=0;j<43;j++){
      const a=rows[j];
      c.fillStyle=a?ink[a.kind]:'#182b41';
      const y=a?Y(a.score):Y(.37*upper);
      c.fillRect(offset+j*step+1,y,Math.max(1,step-2),Y(0)-y);
      if(j%7===0){c.fillStyle=pale;c.fillText(j*2,X(j*2)-5,h-4)}
    }
    c.fillStyle=pale;c.fillText('得分',0,12);c.fillText(level.toFixed(2),0,Y(level)+3);
    c.setLineDash([3,4]);line(c,offset,Y(level),w-pad,Y(level),'#e4edf6');c.setLineDash([]);
    line(c,X(settings.strength),2,X(settings.strength),Y(0),colors.gold,1.6);
    c.fillStyle=colors.gold;c.beginPath();c.arc(X(settings.strength),Y(selected),3.45,0,TAU);c.fill();
  }
  return {trace,sweep,param}
}
