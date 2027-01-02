// Interactive ablation only. Benchmarking runs second.mjs unchanged.
// Standalone spherical projection and observation interface. The learner inserts
// the straight-line arithmetic for a single polynomial in elapsed days.
export function pathWithout(points, day, muted) {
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
  const z0 = muted===0?0:1;
  const z1 = muted===1?0:(jx/(1+Math.abs(jx)));
  const z2 = muted===2?0:Math.abs(dy)*dx;
  const z3 = muted===3?0:(speed/(1+Math.abs(speed)))*dy;
  const z4 = muted===4?0:(ay/(1+Math.abs(ay)));
  const z5 = muted===5?0:(ax/(1+Math.abs(ax)));
  const z6 = muted===6?0:(lat/(1+Math.abs(lat)));
  const z7 = muted===7?0:summer*winter;
  const z8 = muted===8?0:dx;
  const z9 = muted===9?0:Math.abs(dy)*lon;
  const z10 = muted===10?0:(winter/(1+Math.abs(winter)))*lat;
  const z11 = muted===11?0:(jy/(1+Math.abs(jy)));
  const z12 = muted===12?0:winter*speed;
  const z13 = muted===13?0:Math.abs(lon);
  const z14 = muted===14?0:Math.abs(ay)*dy;
  const z15 = muted===15?0:(dy/(1+Math.abs(dy)))*lat;
  const z16 = muted===16?0:ax*speed;
  const z17 = muted===17?0:Math.abs(lat)*lat;
  const z18 = muted===18?0:(summer/(1+Math.abs(summer)));
  const z19 = muted===19?0:winter*dy;
  const z20 = muted===20?0:winter*dx;
  const z21 = muted===21?0:(lat/(1+Math.abs(lat)))*dx;
  const z22 = muted===22?0:dy;
  const z23 = muted===23?0:(summer/(1+Math.abs(summer)))*lon;
  const z24 = muted===24?0:winter*jy;
  const z25 = muted===25?0:(jy/(1+Math.abs(jy)))*lat;
  const z26 = muted===26?0:winter;
  const z27 = muted===27?0:Math.abs(summer)*lon;
  const z28 = muted===28?0:(summer/(1+Math.abs(summer)))*dy;
  const z29 = muted===29?0:summer*speed;
  const z30 = muted===30?0:(ax/(1+Math.abs(ax)))*lat;
  const z31 = muted===31?0:winter*ax;
  const z32 = muted===32?0:Math.abs(jy)*dy;
  const z33 = muted===33?0:(ay/(1+Math.abs(ay)))*dx;
  const ex0 = (8.38296017)*z0 + (286.98410868)*z1 + (-52.79949448)*z2 + (-41.32117657)*z3 + (-14.09227773)*z4 + (287.21813284)*z5 + (162.84925393)*z6 + (-23.38908396)*z7 + (-79.87068759)*z8 + (-81.56691696)*z9 + (151.15748121)*z10 + (12.94576248)*z11 + (-18.81482278)*z12 + (-44.80642832)*z13 + (-48.04007557)*z14 + (263.81401527)*z15 + (12.54832068)*z16 + (-15.09615541)*z17 + (56.25658834)*z18 + (127.97872429)*z19 + (-29.02434753)*z20 + (-12.49597873)*z21 + (182.21477921)*z22 + (-104.13419337)*z23 + (87.74436023)*z24 + (19.44664136)*z25 + (43.53114606)*z26 + (-63.87525918)*z27 + (153.85366534)*z28 + (-16.88301295)*z29 + (101.47319385)*z30 + (27.59366996)*z31 + (-31.66350728)*z32 + (-23.2276517)*z33;
  const ex1 = (44.80616097)*z0 + (-116.80205316)*z1 + (-78.45643134)*z2 + (-14.11848731)*z3 + (120.78690096)*z4 + (-1.30013128)*z5 + (332.88171239)*z6 + (-133.433507)*z7 + (-211.93367818)*z8 + (-152.89763692)*z9 + (149.37926885)*z10 + (120.66192532)*z11 + (-5.53622897)*z12 + (-33.33995928)*z13 + (-15.53826352)*z14 + (80.0535648)*z15 + (-125.17838582)*z16 + (14.91415803)*z17 + (125.50858863)*z18 + (54.3351169)*z19 + (-62.41206231)*z20 + (-150.84246474)*z21 + (206.10064598)*z22 + (-115.45303256)*z23 + (25.95613425)*z24 + (34.60996775)*z25 + (42.27349875)*z26 + (-107.60922695)*z27 + (47.57248743)*z28 + (-33.18828111)*z29 + (-82.32915976)*z30 + (-50.1912885)*z31 + (-14.08591043)*z32 + (-21.23598607)*z33;
  const ex2 = (5.74911883)*z0 + (-73.30101807)*z1 + (86.40456695)*z2 + (-113.02974763)*z3 + (-36.10802779)*z4 + (-113.32542483)*z5 + (-45.30029377)*z6 + (36.83554617)*z7 + (-11.34409275)*z8 + (50.78560311)*z9 + (-47.96870874)*z10 + (-20.01170755)*z11 + (-19.48715891)*z12 + (23.33180313)*z13 + (17.20466928)*z14 + (-172.67800213)*z15 + (46.51914514)*z16 + (-11.5075962)*z17 + (-5.00821592)*z18 + (-94.63008929)*z19 + (7.4158505)*z20 + (23.77653067)*z21 + (-87.33886245)*z22 + (-46.01498865)*z23 + (-37.03506402)*z24 + (-43.52750708)*z25 + (-29.98230639)*z26 + (-29.19039866)*z27 + (-23.01471172)*z28 + (-23.95001559)*z29 + (-75.71544262)*z30 + (-53.81981493)*z31 + (24.83236978)*z32 + (34.36539266)*z33;
  const ny0 = (93.15528691)*z0 + (113.72622692)*z1 + (-20.8897529)*z2 + (-108.80183843)*z3 + (257.85008846)*z4 + (56.70220998)*z5 + (71.58472608)*z6 + (-25.19967568)*z7 + (22.47832047)*z8 + (-13.86326406)*z9 + (60.03083417)*z10 + (243.61415329)*z11 + (-5.3711694)*z12 + (-71.55631321)*z13 + (-24.99329673)*z14 + (181.91667149)*z15 + (-10.52587511)*z16 + (-43.69911035)*z17 + (0.93312327)*z18 + (51.50645303)*z19 + (-13.33327806)*z20 + (27.9630143)*z21 + (-5.80226311)*z22 + (-68.91890541)*z23 + (45.8367872)*z24 + (101.94611074)*z25 + (-31.7820568)*z26 + (1.98589756)*z27 + (48.24657945)*z28 + (-24.31778727)*z29 + (33.331615)*z30 + (-21.3330306)*z31 + (-19.82815173)*z32 + (57.22629564)*z33;
  const ny1 = (152.81434996)*z0 + (-1.42324598)*z1 + (-17.74699661)*z2 + (-90.84896309)*z3 + (-139.35619554)*z4 + (52.2058057)*z5 + (129.0951896)*z6 + (-74.48160629)*z7 + (18.09262251)*z8 + (-57.12299272)*z9 + (68.44085588)*z10 + (-116.02314285)*z11 + (-2.54710515)*z12 + (-133.53088773)*z13 + (-87.58631456)*z14 + (61.33404754)*z15 + (-37.67710136)*z16 + (-57.47437572)*z17 + (-10.02734881)*z18 + (31.62846319)*z19 + (4.17472014)*z20 + (-21.95726366)*z21 + (-49.55602303)*z22 + (-114.50325366)*z23 + (19.74689018)*z24 + (-38.73400648)*z25 + (-47.01118071)*z26 + (25.34413683)*z27 + (59.0155813)*z28 + (-37.9738029)*z29 + (-29.66459685)*z30 + (-33.25495538)*z31 + (-55.71610031)*z32 + (-12.93568454)*z33;
  const ny2 = (-47.1803301)*z0 + (-45.88625167)*z1 + (44.41457672)*z2 + (-23.85463925)*z3 + (-9.77263476)*z4 + (-36.2914422)*z5 + (-50.76265793)*z6 + (19.10150559)*z7 + (-31.41935419)*z8 + (15.2363956)*z9 + (-25.95013104)*z10 + (-13.59565549)*z11 + (-2.52172902)*z12 + (14.9929387)*z13 + (62.53274319)*z14 + (-99.43520273)*z15 + (16.0416926)*z16 + (12.38016169)*z17 + (-3.25977908)*z18 + (-43.55533025)*z19 + (-0.62389457)*z20 + (-12.83902043)*z21 + (-21.75819574)*z22 + (-29.97981208)*z23 + (-21.27965613)*z24 + (-31.26591671)*z25 + (-7.5264136)*z26 + (-20.20354285)*z27 + (-3.2021697)*z28 + (1.82239469)*z29 + (-50.40935706)*z30 + (-16.68205235)*z31 + (45.22430332)*z32 + (3.15081707)*z33;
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
