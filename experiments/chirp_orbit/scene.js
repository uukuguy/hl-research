// Illustrative only. Orbit phase and separation are shared with the injected chirp.
// This canvas never uses an image as a texture. Light and dust are drawn in place.
function binaryScene(canvas) {
  const {sin,cos,sqrt,abs,exp,pow,PI,atan2,min,max}=Math;
  const sq=v=>v*v, clamp=Binary.clamp, ctx=canvas.getContext("2d",{alpha:false});
  const layer=(w,h)=>{const l=document.createElement("canvas");l.width=w;l.height=h;return l};
  let state=746134;
  const random=()=>((state=Math.imul(1664525,state)+1013904223|0)>>>0)/4294967296;
  const dust=(x,y)=>.53+.19*sin(5*x+sin(y))+.12*cos(8*y+x)+.08*sin(15*x-13*y)+.04*sin(26*y+8*x);
  function accretion(){
    const r=132, w=r*8,h=r*4,l=layer(w,h), c=l.getContext("2d");
    const map=c.createImageData(w,h), p=map.data;
    for(let j=0,i=0;j<h;j++)for(let k=0;k<w;k++,i+=4){
      const x=(k-w/2)/r,y=(j-h/2)/r;
      const d=Math.hypot(x,y)+.0001;
      if(d<.91)continue;
      const phi=atan2(y,x),side=.83-.49*x/d,bend=y*(1-.96/(d*d));
      const a=bend*.93+(.5+.5*Math.tanh(y*5.2))*max(0,.62-abs(x)*.17)/(d*d*d);
      const edge=d-1, ring=exp(-abs(edge)*16),rim=exp(-sq(edge*104));
      const uneven=.84+.08*sin(9*phi)+.1*sin(21*phi+30*d)+.13*random();
      const corona=(.42*exp(-abs(edge)*3)+ring*1.16+rim*2.2)*side*uneven;
      const orbit=sqrt(x*x+sq(a/.16)+.1);
      const grain=dust(orbit*2.5+.11*sin(phi*3+orbit),phi*2+sin(orbit/2));
      const stria=.65+.48*random()+.17*sin(93*orbit+.69*sin(6*phi)+.4*sin(38*orbit));
      const disk=4.85/(1+.31*orbit*orbit)*exp(-abs(a)*1.8)*(.24+1.33*grain)*stria*(.67+.32*side);
      const cold=exp(-abs(bend)*1.25)*exp(-d*.45)*(.3+random()*.7);
      const smooth=clamp((d-.91)*12,0,1), t=(disk+2.7*corona)*smooth;
      p[i]=84*t+5*cold;p[i+1]=37*t+4.8*t*t+19*cold;p[i+2]=13*t+4.8*t*t+40*cold;
      p[i+3]=255*min(1,2-abs(y),4-abs(x));
    }
    c.putImageData(map,0,0);
    return l;
  }
  const disk=accretion();
  let w,h,sky,ratio,cx,cy,geom;
  function resize(){
    const W=canvas.clientWidth,H=canvas.clientHeight,dpr=min(2,devicePixelRatio||1);
    if(W===w&&H===h&&ratio===dpr)return;
    w=W;h=H;ratio=dpr;cx=w/2;cy=h*.52;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);sky=layer(canvas.width,canvas.height);
    const c=sky.getContext('2d');c.scale(dpr,dpr);
    c.fillStyle='#030811';c.fillRect(0,0,w,h);
    const fog=(x,y,r,rgb,alpha)=>{
      const g=c.createRadialGradient(x,y,0,x,y,r);
      g.addColorStop(0,'rgba('+rgb+','+alpha+')');g.addColorStop(1,'rgba('+rgb+',0)');
      c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r)
    };
    state=7893762;
    fog(cx,cy,w*.55,'15,41,74',.53);
    c.globalCompositeOperation='lighter';
    for(let i=0;i<280;i++){
      const x=random()*w, y=h*.67-.26*h*x/w+(random()-.5)*h*.73;
      fog(x,y,(.06+.21*random())*h,i%5?'24,53,83':'69,46,85',.03+.05*random());
    }
    for(let i=0;i<w*h*.006;i++){
      const x=random()*w,y=random()*h,s=.22+.82*pow(random(),6);
      c.fillStyle='rgba(192,222,255,'+(.14+random()*.64)+')';
      c.beginPath();c.arc(x,y,s,0,TAU);c.fill();
      if(s>.98)fog(x,y,5,'92,157,255',.35);
    }
  }
  function circle(x,y,r,color){
    ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fillStyle=color;ctx.fill();
  }
  function flare(x,y,rx,ry,alpha){
    ctx.save();ctx.translate(x,y);ctx.scale(rx,ry);ctx.globalCompositeOperation='lighter';
    const g=ctx.createRadialGradient(0,0,0,0,0,1);
    g.addColorStop(0,'rgba(255,250,234,'+alpha+')');g.addColorStop(.18,'rgba(255,179,81,'+alpha*.75+')');
    g.addColorStop(.6,'rgba(255,92,28,'+alpha*.15+')');g.addColorStop(1,'rgba(255,145,88,0)');
    ctx.fillStyle=g;ctx.fillRect(-1,-1,2,2);ctx.restore();
  }
  function body(x,y,R,tilt,lum,phase){
    ctx.save(); ctx.translate(x,y);ctx.rotate(tilt);
    circle(0,0,R*.995,'#010207');
    ctx.globalCompositeOperation='lighter';ctx.globalAlpha=lum;
    ctx.drawImage(disk,-R*4,-R*2,R*8,R*4);
    for(let i=0;i<125;i++){
      const d=1.25+1.6*((i*331)%127)/127;
      const a=i*8.395+phase*2.25*pow(d,-1.5);
      const X=d*cos(a),Y=d*.15*sin(a);
      if(abs(X)<1.05)continue;
      ctx.strokeStyle='rgba(255,182,91,'+(.27*lum)+')';ctx.lineWidth=.65;
      ctx.beginPath();ctx.moveTo(X*R,Y*R);ctx.lineTo(R*d*cos(a+.043),R*.15*d*sin(a+.043));ctx.stroke();
    }
    flare(-1.06*R,0,R*.42,R*.18,.79*lum);
    ctx.restore();
  }
  function orbitArc(r,flatten,phase,alpha){
    ctx.save();ctx.translate(cx,cy);ctx.scale(1,flatten);
    ctx.strokeStyle='rgba(175,212,245,'+alpha+')';ctx.lineWidth=1;
    ctx.setLineDash([2,5]);ctx.beginPath();ctx.arc(0,0,r,0,TAU);ctx.stroke();
    ctx.setLineDash([]);ctx.lineWidth=1.55;
    for(let i=0;i<17;i++){
      ctx.strokeStyle='rgba(255,187,100,'+(i*alpha/12)+')';
      ctx.beginPath();ctx.arc(0,0,r,phase-1.36+i*.08,phase-1.27+i*.08);ctx.stroke();
    }
    ctx.restore()
  }
  function frame(s,p,u,glow){
    resize();
    if(!w||!h)return;
    ctx.drawImage(sky,0,0,w,h);
    const flatten=.62, A=s.a/p.m,B=1-A;
    const scale=min(.51*w,1.02*h)/max(1,max(A,B)*1.53);
    const before=min(1,u/.76), dive=clamp((u-.76)/.098,0,1), after=clamp((u-.858)/.142,0,1);
    const t=p.dur*(1-pow(1-before,1.36)), {phase,R,f}=p.coords(t);
    const a=phase+dive*2.6,sep=scale*R/13*(1-dive*dive);
    const x=sep*cos(a),y=sep*sin(a)*flatten;
    geom={scale,flatten,cx,cy,ax:cx-B*x,ay:cy-B*y,bx:cx+A*x,by:cy+A*y,A,B};
    const rad=scale*.33, fade=clamp(sep/(rad*1.5),0,1);
    const ra=rad*(.13+.87*A),rb=rad*(.13+.87*B);
    if(!after){
      orbitArc(sep*A,flatten,a,.45*fade);orbitArc(sep*B,flatten,a+PI,.32*fade);
      circle(cx,cy,1.4,'#ffb670');
    }
    if(u>0){
      for(let j=0;j<7;j++){
        const tr=(before*2.5+1.25*dive+1.8*after+j/7)%1;
        const rr=scale*(.14+tr);
        ctx.strokeStyle='rgba(149,211,255,'+(.17*(1-tr)*min(1,u*16))+')';ctx.lineWidth=1;
        ctx.beginPath();ctx.ellipse(cx,cy,rr,rr*.75,-.18,0,TAU);ctx.stroke();
      }
    }
    if(!after){
      const left=()=>body(geom.ax,geom.ay,ra,-.23+.06*sin(a),1,a),
            right=()=>body(geom.bx,geom.by,rb,-.34+.06*sin(a),.87,a+PI);
      if(y>0){left();right()}else{right();left()}
    }else{
      const extra=exp(-4*after);
      body(cx,cy,rad*(.92+.065*extra*sin(after*27)),-.265+.15*extra*cos(after*18),1,a+after*5);
      for(let i=0;i<3;i++){
        const r=scale*(.26+i*.13+after*.91);
        ctx.strokeStyle='rgba(255,207,122,'+(.58*exp(-after*3))+')';ctx.lineWidth=1.1;
        ctx.beginPath();ctx.ellipse(cx,cy,r,r*.8,-.21,0,TAU);ctx.stroke();
      }
    }
    const flash=exp(-sq((u-.857)/.037));
    if(flash>.001&&glow){
      flare(cx,cy,scale*.88,scale*.63,.83*flash);
      flare(cx,cy,w*.72,h*.056,flash);
    }
    return {t,f,after,dive};
  }
  function polar(e,which=0){
    const box=canvas.getBoundingClientRect(), X=e.clientX-box.left,Y=e.clientY-box.top;
    const g=geom, dx=X-g.cx,dy=(Y-g.cy)/g.flatten;
    const index=which||((X-g.ax)**2+(Y-g.ay)**2<(X-g.bx)**2+(Y-g.by)**2?1:2);
    const mult=index===1?-g.B:g.A;
    return {which:index,r:clamp(Math.hypot(dx,dy)/Math.abs(mult)*13/g.scale,8,16),angle:atan2(dy/mult,dx/mult)};
  }
  return {frame,polar}
}
