/* A procedural binary portrait. The arcs are an illustration, never sensor data. */
function skyImage(canvas, pair = 1, offset = 0) {
  const w=canvas.width, h=canvas.height, ctx=canvas.getContext('2d');
  const pix=ctx.createImageData(w,h), img=pix.data;
  const abs=Math.abs,exp=Math.exp,sq=v=>v*v,pow=Math.pow, sin=Math.sin,cos=Math.cos,atan=Math.atan2;
  let seed=21219165;
  function rnd(){ seed=Math.imul(seed,1664525)+1013904223|0; return (seed>>>0)/4294967296; }
  function dust(x,y){return .53+.19*sin(5*x+sin(y))+.12*cos(8*y+x)+.08*sin(15*x-13*y)+.04*sin(26*y+8*x)}
  const worlds=[[.44+offset,.56,.243,-.27,1],[.762-offset,.362,.121,-.33,.80]];
  for(let y=0,i=0;y<h;y++) for(let x=0;x<w;x++,i+=4){
    const u=x/w,v=y/h,D=w/h;
    let r=5,g=12,b=21;
    const haze=(.2+dust(1.3*u,1.7*v))*(.5+.5*rnd())*exp(-sq((v-.51+(.64-u)*.2)*1.9));
    r+=haze*5;g+=haze*10;b+=haze*18;
    for(let j=1;j>=0;--j){
      if(j&&!pair)continue;
      const [cx,cy,R,theta,L]=worlds[j];
      const dx=(u-cx)*D/R, dy=(v-cy)/R, ca=cos(theta), sa=sin(theta);
      let X=dx*ca+dy*sa, Y=dy*ca-dx*sa;
      const d=Math.hypot(X,Y)+.0001;
      if(d<.909){r=1;g=3;b=6;break;}
      const az=atan(Y,X),side=.79-.41*X/d, bend=Y*(1-.96/(d*d));
      const a=bend*.93+(.5+.5*Math.tanh(Y*5.2))*Math.max(0,.62-abs(X)*.17)/pow(d,3);
      const edge=d-1, thin=exp(-sq(edge*125)), ring=exp(-abs(edge)*15);
      const uneven=.82+.08*sin(9*az)+.1*sin(21*az+30*d)+.13*rnd();
      const corona=(.35*exp(-abs(edge)*3.0)+ring*1.24+thin*1.8)*side*uneven;
      const orbit=Math.sqrt(X*X+sq(a/.168)+.1);
      const fall=1/(1+.31*pow(orbit,2));
      const turbulent=dust(orbit*2.5+.11*sin(az*3+orbit),az*2+sin(orbit/2));
      const mottle=(.23+1.34*turbulent)*(.68+.48*rnd()+.15*sin(93*orbit+.69*sin(6*az)+.4*sin(38*orbit)));
      const disk=4.6*fall*exp(-abs(a)*1.8)*mottle*(.67+.31*side);
      const cold=exp(-abs(bend)*1.25)*exp(-d*.45)*(.3+rnd()*.7);
      const opacity=Math.min(1,Math.max(0,(d-.91)*12));
      const t=(disk + 2.8*corona)*L*opacity;
      r=(r+79*t+5*cold)*opacity;
      g=(g+38*t+4.8*t*t+19*cold)*opacity;
      b=(b+14*t+4.8*t*t+40*cold)*opacity;
    }
    img[i]=r;img[i+1]=g;img[i+2]=b;img[i+3]=255;
  }
  ctx.putImageData(pix,0,0);
  for(let i=0;i<w*h*.002;i++){
    const x=rnd(),y=rnd();
    if(worlds.some(([u,v,R])=>Math.hypot((x-u)*w/h,y-v)<R*1.05))continue;
    const s=pow(rnd(),4)*h/700+.34;
    ctx.fillStyle='rgba(196,225,249,'+(.1+rnd()*.63)+')';
    ctx.beginPath(); ctx.arc(x*w,y*h,s,0,2*Math.PI);ctx.fill();
  }
}
