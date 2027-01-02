// Standalone spherical projection and observation interface. The learner inserts
// the straight-line arithmetic for a single polynomial in elapsed days.
export function pathOf(points, day) {
  if (points.length !== 5 ||
      points.some(p => p.length !== 2 || !p.every(Number.isFinite) || Math.abs(p[0])>90) ||
      !Number.isInteger(day) || day < 0 || day > 365) {
    throw new RangeError("five six-hour latitude/longitude fixes and a zero-based day required");
  }
  const R=6371.0088, rad=Math.PI/180;
  const {cos,sin,hypot,asin,atan2,max,min}=Math;
  const [a,b]=points[4].map(v=>v*rad);
  function motion(k) {
    const p=points[k][0]*rad,l=points[k][1]*rad-b;
    const x=cos(p)*sin(l),y=cos(a)*sin(p)-sin(a)*cos(p)*cos(l);
    const z=sin(a)*sin(p)+cos(a)*cos(p)*cos(l);
    const h=hypot(x,y), scale=-R*atan2(h,z)/max(1e-14,h)*4/(4-k);
    return [scale*x,scale*y];
  }
  const [east,north]=motion(0),[u,v]=motion(2),[s,t]=motion(3);
  const phase=2*Math.PI*day/365.25;
  const lat=(points[4][0]-20)/10,lon=(((points[4][1]-140+180)%360+360)%360-180)/40;
  const summer=sin(phase),winter=cos(phase),dx=east/400,dy=north/400;
  const ax=(u-east)/180,ay=(v-north)/180,jx=(s-u)/180,jy=(t-v)/180;
  const speed=hypot(dx,dy);
  // INSERT CORRECTIONS
  const line=[];
  for(let k=1;k<=20;k++){
    const days=k/4,m=(days-1)/4,n=(days-1)*(days-3)/8;
    const X=days*(east+ex0+ex1*m+ex2*n),Y=days*(north+ny0+ny1*m+ny2*n);
    const radius=hypot(X,Y)/R, angle=atan2(X,Y);
    const phi=asin(min(1,max(-1,sin(a)*cos(radius)+cos(a)*sin(radius)*cos(angle))));
    const lam=b+atan2(sin(angle)*sin(radius)*cos(a),cos(radius)-sin(a)*sin(phi));
    line.push([phi/rad,((lam/rad+180)%360+360)%360-180]);
  }
  return line;
}
