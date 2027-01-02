// Dimensionless orbital radius is expressed in GM/c². Masses are detector-frame
// solar masses. All signal times are in seconds. This is a teaching model only.
export const Binary = (() => {
  const fs=2048, n=8*fs, pi=Math.PI, tSun=4.9254909476412675e-6;
  const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
  const defaults={a:36,b:24,r:13,angle:-0.41,strength:19,at:4.8,delay:6,noise:0,glitch:false};
  function model({a,b,r,angle}) {
    const m=a+b, eta=a*b/(m*m), tm=tSun*m, mc=m*eta**.6, c=5*tm/(256*eta);
    const freq=R=>1/(pi*tm*R**1.5);
    const dur=c*(r**4-6**4);
    const f0=freq(r), f1=freq(6), tail=Math.min(.075,140*tm);
    // A quadrupole inspiral ends at a Schwarzschild ISCO proxy. The
    // subsequent exponentially damped tail has no numerical-relativity claim.
    const hzRing=clamp(0.48/(2*pi*tm),1.35*f1,740);
    const coords=t=>{
      const R=t>=dur?6:Math.max(6**4,r**4-clamp(t,0,dur)/c)**.25;
      const phase=angle+(r**2.5-R**2.5)/(32*eta);
      return {R,phase,f:freq(R)};
    };
    return {m,eta,tm,mc,dur,f0,f1,tail,hzRing,coords,km:r*tm*299792.458,cycles:(r**2.5-6**2.5)/(64*pi*eta)};
  }
  // The analytic amplitude (1/R) is shaped with a fixed, illustrative
  // low-frequency roll-off. The sum of squares of the two injected channels,
  // in units of the assumed white-noise sigma 32, is strength².
  function pulse(p, t) {
    if(t<0 || t>p.dur+p.tail) return 0;
    const {R,phase,f}=p.coords(t), u=Math.max(0,t-p.dur);
    const fade=.5-.5*Math.cos(pi*clamp(t/Math.min(p.dur*.2,.018),0,1));
    const end=clamp((p.tail-u)/(.3*p.tail),0,1);
    const amp=6/R/Math.sqrt(1+(62/f)**6);
    return fade*amp*end*Math.cos(2*phase+2*pi*p.hzRing*u)*Math.exp(-u/(14*p.tm));
  }
  function mix(settings,background) {
    if (background.length!==2*n) throw new Error('Expected one 8-second pair');
    const p=model(settings), src=new Float32Array(2*n), x=background.slice(), at=settings.at;
    const start=at-p.dur, delay=settings.delay*.001;
    if(start<.01||at+p.tail>7.99) throw new Error('Injection outside the observation');
    let energy=0;
    for(let j=Math.floor((start-.01)*fs); j<Math.ceil((at+p.tail+.01)*fs); ++j) {
      const t=j/fs-start, left=pulse(p,t), right=-.83*pulse(p,t-delay);
      src[j]=left; src[n+j]=right; energy+=left*left+right*right;
    }
    const scale=settings.strength*32/Math.sqrt(Math.max(1e-20,energy));
    for(let i=0;i<x.length;i++){src[i]*=scale; x[i]+=src[i]}
    if(settings.glitch) for(let i=0;i<fs*2;++i){
      const t=i/fs-1.34;
      if(Math.abs(t)<.08)x[i]+=32*147*Math.exp(-.5*(t/.008)**2)*Math.cos(2*pi*92*t);
    }
    return {x,src,p,start,at};
  }
  function verdict(result,settings,threshold) {
    const alarm=result.score>threshold,delta=result.time-settings.at, timing=Math.abs(delta)<=.2;
    if(!settings.strength)return {kind:alarm?'false':'quiet',alarm,delta:null,correct:!alarm};
    return {kind:!alarm?'miss':timing?'ok':'far',alarm,delta,correct:alarm&&timing};
  }
  return {model,pulse,mix,verdict,clamp,defaults};
})();
