const FS=2048, N=8*FS, TAU=2*Math.PI, colors={h:'#7ee3eb',l:'#b6acff',gold:'#ffb36c',muted:'#90a7be'};
function decode64(str) {
  const text=atob(str), buf=new Uint8Array(text.length);
  for(let i=0;i<text.length;i++)buf[i]=text.charCodeAt(i);
  return buf;
}
function engine(bytes) {
  const mod=new WebAssembly.Module(bytes);
  if(WebAssembly.Module.imports(mod).length) throw Error('模块出现外部依赖');
  const api=new WebAssembly.Instance(mod).exports, buffer=api.memory.buffer;
  const src=new Float32Array(buffer,api.input(),2*N),out=new Float32Array(buffer,api.response(),4096);
  const branches=new Float32Array(buffer,api.branch(),4096);
  return (data)=>{
    src.set(data);const index=api.run();
    return {score:out[index],time:(index+.5)/512,k:branches[index],curve:out.slice()};
  };
}
function transform(raw,flip,spike) {
  const x=raw.slice();
  if(flip) for(let d=0;d<2;d++)x.subarray(d*N,(d+1)*N).reverse();
  if(spike) for(let i=0;i<N;i++){
    const t=i/FS-1.34;
    if(Math.abs(t)<.08)x[i]+=32*147*Math.exp(-.5*(t/.008)**2)*Math.cos(TAU*92*t);
  }
  return x;
}
function fft(re,im,inverse=false){
  const n=re.length;
  for(let i=1,j=0;i<n;i++){
    let b=n>>1;
    for(;j&b;b>>=1)j^=b;
    j^=b;
    if(i<j){let t=re[i];re[i]=re[j];re[j]=t;t=im[i];im[i]=im[j];im[j]=t;}
  }
  for(let h=1;h<n;h*=2){
    const step=(inverse?1:-1)*Math.PI/h, wr=Math.cos(step), wi=Math.sin(step);
    for(let k=0;k<n;k+=2*h){
      let c=1,s=0;
      for(let j=k;j<k+h;j++){
        const p=j+h, r=re[p]*c-im[p]*s, v=re[p]*s+im[p]*c;
        re[p]=re[j]-r;im[p]=im[j]-v;re[j]+=r;im[j]+=v;
        const tmp=c*wr-s*wi;s=s*wr+c*wi;c=tmp;
      }
    }
  }
}
function modelShape(k,name){
  const phys=['pure','relative_physics'].includes(name);
  return {p:phys?5/3:k<6?2.5:k<12?2.25:2,r:2.625*1.1839160486216773**k,
          sign:name==='relative_reverse'?-1:1,phys};
}
function ridge(s,f){return s.r*(80/f)**s.p/(TAU*f);}
function synth(shape){
  // A sonification of the fitted, analytic chirp. Never presented as raw LIGO audio.
  const n=4096,re=new Float64Array(n),im=new Float64Array(n);
  for(let j=50;j<640;j++){
    const f=j/2,phase=-shape.sign*shape.r*(80/f)**shape.p/shape.p-TAU*f*1.05;
    const delay=ridge(shape,f);
    const u=f/10, idx=Math.floor(u), a=DATA.envelope;
    const e=shape.phys?(100/f)**(7/6)/Math.sqrt(1+(60/f)**6)/(1+(f/300)**12):a[idx]+(u-idx)*(a[idx+1]-a[idx]);
    const gain=e*Math.min(1,Math.max(0,6-10*delay))*Math.min(1,(320-f)*6/320);
    re[j]=gain*Math.cos(phase);im[j]=gain*Math.sin(phase);
  }
  fft(re,im,true);
  return re.slice(0,Math.round(1.8*FS));
}
function observed(x,start,sec){
  // Same H1 data as the plot, with soft limiting for safe playback.
  const n=Math.floor(sec*FS), y=new Float64Array(n);
  const a=Float64Array.from(x.subarray(0,N)),b=new Float64Array(N);fft(a,b);
  for(let j=0;j<N;j++){
    const f=Math.min(j,N-j)/8;
    if(f<25 || f>330){a[j]=0;b[j]=0}
  }
  fft(a,b,true);
  for(let i=0;i<n;i++)y[i]=Math.tanh(a[Math.floor(start*FS)+i]/(N*96));
  return y;
}
let audioContext, audioSource, stopTimer;
function stopAudio(){
  if(audioSource){audioSource.onended=null;try{audioSource.stop()}catch{}audioSource=null}
  clearTimeout(stopTimer);
  for(const id of ['hear','tone'])document.getElementById(id)?.removeAttribute('data-playing');
}
async function playSamples(samples,button){
  if(button.dataset.playing){stopAudio();return}
  stopAudio();
  try {
    audioContext??=new AudioContext();
    await audioContext.resume();
    const ac=audioContext, rate=ac.sampleRate, n=Math.floor(samples.length*rate/FS);
    const buff=ac.createBuffer(1,n,rate),out=buff.getChannelData(0);
    let peak=1e-10;
    for(const v of samples)peak=Math.max(peak,Math.abs(v));
    for(let i=0;i<n;i++){
      const u=i*FS/rate, k=Math.floor(u), f=u-k, a=samples[k]||0, b=samples[k+1]||0;
      out[i]=(a+(b-a)*f)/peak*.36*Math.min(1,i/(rate*.04),(n-i)/(rate*.06));
    }
    const source=ac.createBufferSource();source.buffer=buff;source.connect(ac.destination);
    source.onended=()=>{if(audioSource===source)stopAudio()};audioSource=source;
    button.dataset.playing='1';source.start();
  } catch {document.getElementById('timecap').textContent='音频受限，可下载后在浏览器播放';}
}
function canvas2d(canvas){
  const ratio=Math.min(2,devicePixelRatio||1),w=canvas.clientWidth,h=canvas.clientHeight;
  canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
  const c=canvas.getContext('2d');c.setTransform(ratio,0,0,ratio,0,0);return [c,w,h];
}
function strokeWave(c,arr,offset,a,b,x,y,w,h,ink,compress=1) {
  c.strokeStyle=ink;c.lineWidth=1;c.beginPath();
  for(let j=0;j<w;j++){
    const t=Math.floor(a+j/w*(b-a)),stop=Math.min(b,Math.max(t+1,Math.ceil(a+(j+1)/w*(b-a))));
    let lo=Infinity,hi=-Infinity;
    for(let n=t;n<stop;n++){const z=arr[offset+n];lo=Math.min(lo,z);hi=Math.max(hi,z)}
    c.moveTo(x+j+.5,y-Math.tanh(hi/compress)*h*.48);
    c.lineTo(x+j+.5,y-Math.tanh(lo/compress)*h*.48+.7);
  } c.stroke();
}
function spectrum(x,start,span,w,h) {
  const W=Math.max(24,Math.round(w*.72)),H=76;
  const cv=document.createElement('canvas');cv.width=W;cv.height=H;
  const ctx=cv.getContext('2d'),pixels=ctx.createImageData(W,H),p=pixels.data;
  const real=new Float64Array(512),imag=new Float64Array(512),taper=new Float64Array(128);
  for(let j=0;j<128;j++)taper[j]=.5-.5*Math.cos(TAU*j/127);
  const map=[[5,13,26],[12,29,54],[16,47,76],[27,84,113],[53,139,158],[224,147,96],[255,211,123],[255,249,209]];
  for(let u=0;u<W;u++){
    const middle=Math.round((start+(u+.5)/W*span)*FS);
    for(let j=0;j<128;j++){
      const a=middle+j-64;
      real[j]=(a<0||a>=N)?0:x[a]*taper[j]/32;
      imag[j]=(a<0||a>=N)?0:x[N+a]*taper[j]/32;
    }
    real.fill(0,128);imag.fill(0,128);fft(real,imag);
    for(let k=0;k<H;k++){
      const j=5+k,l=512-j;
      const energy=(real[j]**2+imag[j]**2+real[l]**2+imag[l]**2)/192;
      const v=Math.min(6.999,Math.log1p(energy)*2.35),q=Math.floor(v),off=4*((H-1-k)*W+u);
      for(let a=0;a<3;a++)p[off+a]=map[q][a]*(1-v+q)+map[q+1][a]*(v-q);
      p[off+3]=255;
    }
  }
  ctx.putImageData(pixels,0,0);return cv;
}
function renderTrace(canvas,x,pred,shape,range,show,marker){
  const [c,W,H]=canvas2d(canvas);if(!W)return;
  const left=40,right=W-13,w=right-left,h=H-28;
  const [start,dur]=range, X=t=>left+(t-start)*w/dur;
  const line=(x,y,X,Y,color)=>{c.strokeStyle=color;c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke()};
  c.font='11px monospace';c.textAlign='end';c.textBaseline='middle';
  c.fillStyle=colors.muted;
  const sy=h*.36, sh=h*.39;
  c.drawImage(spectrum(x,start,dur,w,sh),left,sy,w,sh);
  const ticks=w>510?8:4;
  for(let j=0;j<=ticks;j++){
    const t=start+j*dur/ticks,f=X(t);
    line(f,7,f,h+6,'rgba(159,195,228,.14)');
    c.textAlign='center';c.fillStyle=colors.muted;c.fillText(t.toFixed(dur>2?1:2),f,H-11);
  }
  c.textAlign='right';
  for(const [j,key,ink] of [[0,'H1',colors.h],[1,'L1',colors.l]]){
    const y=h*(.102+.155*j);
    c.fillStyle=ink;c.fillText(key,left-8,y);
    line(left,y,right,y,'rgba(137,167,203,.22)');
    strokeWave(c,x,j*N,Math.floor(start*FS),Math.min(N,Math.floor((start+dur)*FS)),left,y,w,h*.151,ink,125);
  }
  c.fillStyle=colors.muted;c.fillText('320',left-8,sy+5);c.fillText('Hz',left-8,sy+.5*sh);c.fillText('20',left-8,sy+sh-5);
  if(show){
    const top=h*.79,bottom=h+.02*h,max=Math.max(1e-6,pred.score);
    c.fillStyle=colors.gold;c.fillText('响应',left-6,(top+bottom)/2);
    c.beginPath();c.strokeStyle=colors.gold;c.lineWidth=1.3;
    const first=Math.max(0,Math.floor(start*512)),end=Math.min(4095,Math.ceil((start+dur)*512));
    for(let j=first;j<=end;j++){
      let x=X((j+.5)/512),y=bottom-(bottom-top)*pred.curve[j]/max;
      if(j===first)c.moveTo(x,y);else c.lineTo(x,y);
    }
    c.stroke();c.lineTo(right,bottom);c.lineTo(left,bottom);c.fillStyle='#ffb36c12';c.fill();
    c.save();c.beginPath();c.rect(left,sy,w,sh);c.clip();
    c.beginPath();c.strokeStyle='#ffe1a6';c.lineWidth=1.65;c.shadowColor='#ff8b2a';c.shadowBlur=4;
    for(let f=25;f<=300;f++){
      const delay=ridge(shape,f);
      if(delay<.6)c.lineTo(X(pred.time-shape.sign*delay),sy+sh*(320-f)/300);
    }c.stroke();c.restore();
    if(pred.time>=start && pred.time<=start+dur){
      const x=X(pred.time);
      c.lineWidth=1.1;line(x,5,x,bottom,'#ffac69e0');
      c.beginPath();c.moveTo(x-4,0);c.lineTo(x+4,0);c.lineTo(x,6);c.fillStyle=colors.gold;c.fill();
    }
  }else{
    c.fillStyle=colors.muted;c.textAlign='center';c.fillText('先看信号，再揭晓程序的判断',left+w/2,.88*h);
  }
  if(marker!==null && marker>=start && marker<=start+dur){
    c.save();c.setLineDash([3,4]);c.lineWidth=1;
    line(X(marker),3,X(marker),h+3,'#e8f6ffbd');c.restore();
  }
}
