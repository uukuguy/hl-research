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
  // Generated corrections in km per day, using path information only.
  const z0 = 1;
  const z1 = dx*speed;
  const z2 = ax;
  const z3 = lat;
  const z4 = summer*winter;
  const z5 = jy;
  const z6 = dy*speed;
  const z7 = lon*dy;
  const z8 = jx;
  const z9 = lat*winter;
  const z10 = ay;
  const z11 = winter*speed;
  const z12 = lat*dx;
  const z13 = lon*lon;
  const z14 = jy*jy;
  const z15 = lon;
  const z16 = dx*ay;
  const z17 = dx*jx;
  const z18 = lat*lon;
  const ex0 = (47.44398028)*z0 + (-55.433474)*z1 + (166.17538487)*z2 + (136.15528005)*z3 + (-127.25273937)*z4 + (-0.0339776)*z5 + (40.11884147)*z6 + (-40.88660955)*z7 + (165.37090765)*z8 + (61.64892927)*z9 + (-19.44380802)*z10 + (53.39982659)*z11 + (-13.90919983)*z12 + (-60.84084625)*z13 + (-42.30767664)*z14 + (-38.32796865)*z15 + (-26.02345261)*z16 + (11.41234528)*z17 + (-44.75097649)*z18;
  const ex1 = (61.18663487)*z0 + (-129.11547474)*z1 + (-89.25341764)*z2 + (116.11582494)*z3 + (-108.70333899)*z4 + (46.50350844)*z5 + (58.46189195)*z6 + (-58.89188137)*z7 + (-87.45279117)*z8 + (18.54138899)*z9 + (49.81425468)*z10 + (13.86008584)*z11 + (-75.35305335)*z12 + (-24.88564603)*z13 + (-6.99693576)*z14 + (-70.2225764)*z15 + (-19.09816429)*z16 + (-59.55371654)*z17 + (-40.43153606)*z18;
  const ex2 = (-0.59165954)*z0 + (22.99864084)*z1 + (-46.07516258)*z2 + (-45.53472442)*z3 + (-2.11575417)*z4 + (7.82555545)*z5 + (-43.52641344)*z6 + (5.80655195)*z7 + (-48.98009296)*z8 + (-8.80393674)*z9 + (-5.28179519)*z10 + (-56.65856377)*z11 + (35.66081625)*z12 + (2.74756065)*z13 + (8.32200008)*z14 + (-19.84895935)*z15 + (25.57760483)*z16 + (3.1463286)*z17 + (4.10889581)*z18;
  const ny0 = (101.9594908)*z0 + (3.70751787)*z1 + (25.97091437)*z2 + (50.58286776)*z3 + (-38.06541915)*z4 + (137.90207868)*z5 + (-55.18107166)*z6 + (7.52846953)*z7 + (77.1162576)*z8 + (32.37125952)*z9 + (135.53960066)*z10 + (-2.43651614)*z11 + (13.5644146)*z12 + (-78.87284196)*z13 + (-31.27519587)*z14 + (24.43584123)*z15 + (27.54069901)*z16 + (25.53957938)*z17 + (-14.87327679)*z18;
  const ny1 = (92.47579582)*z0 + (-3.51029453)*z1 + (-4.60881566)*z2 + (2.20135737)*z3 + (-34.35252636)*z4 + (-56.58542325)*z5 + (-84.4131411)*z6 + (-2.09045013)*z7 + (-3.78049744)*z8 + (42.02109795)*z9 + (-76.01238597)*z10 + (-19.73563965)*z11 + (-7.37559832)*z12 + (-67.01432955)*z13 + (-31.17604677)*z14 + (18.96399003)*z15 + (-11.53950207)*z16 + (-0.02879877)*z17 + (-34.39695593)*z18;
  const ny2 = (-21.72009607)*z0 + (6.72465057)*z1 + (-13.44554854)*z2 + (-30.93540777)*z3 + (0.62678255)*z4 + (-14.76335527)*z5 + (2.30307117)*z6 + (7.13764763)*z7 + (-25.22203729)*z8 + (-1.16580512)*z9 + (-8.28782442)*z10 + (-26.25470382)*z11 + (8.56068894)*z12 + (-22.17936195)*z13 + (18.41994037)*z14 + (0.21953471)*z15 + (12.04772154)*z16 + (-8.62815984)*z17 + (-7.64143774)*z18;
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
