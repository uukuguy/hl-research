// All scenery is built locally. Only the poses from the integrator move the vehicle.
function makeRenderer(canvas) {
  const T = THREE,
    { PI, sin, cos, min, max, abs, pow } = Math,
    tau = 2 * PI;
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(53, 2, 0.04, 460);
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    powerPreference: "high-performance",
    preserveDrawingBuffer: true,
  });
  renderer.outputColorSpace = T.SRGBColorSpace;
  const V = (...v) => new T.Vector3(...v),
    C = (s) => new T.Color(s);
  const group = (parent = scene) => {
    const g = new T.Group();
    parent.add(g);
    return g;
  };
  const matte = (color) => new T.MeshLambertMaterial({ color });
  const gloss = (color, shininess = 45) =>
    new T.MeshPhongMaterial({ color, shininess, specular: 0x77899b });
  const light = (color, side = T.FrontSide) =>
    new T.MeshBasicMaterial({ color, side });
  const fixed = sequence(72071);
  const coal = matte(0x253342),
    black = gloss(0x101720, 16),
    white = gloss(0xd7dadd),
    silver = gloss(0x8499a4),
    hazard = matte(0xe55414),
    hot = light(0xff672b),
    ice = light(0xbdf5ff),
    pearl = light(0xfff8de),
    steel = matte(0x415365),
    dark = matte(0x16222b);
  const cuboid = new T.BoxGeometry(1, 1, 1),
    ball = new T.SphereGeometry(1, 20, 12);
  function mesh(geo, mat, x = 0, y = 0, z = 0, parent = scene) {
    const m = new T.Mesh(geo, mat);
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  }
  function box(x, y, z, w, h, d, mat, parent = scene) {
    const m = mesh(cuboid, mat, x, y, z, parent);
    m.scale.set(w, h, d);
    return m;
  }
  function markers(dim, positions, mat, parent = scene) {
    const m = new T.InstancedMesh(cuboid, mat, positions.length),
      tmp = new T.Object3D();
    tmp.scale.set(...dim);
    positions.forEach(([x, y, z, roll = 0, angle = 0], i) => {
      tmp.rotation.set(0, angle, roll);
      tmp.position.set(x, y, z);
      tmp.updateMatrix();
      m.setMatrixAt(i, tmp.matrix);
    });
    parent.add(m);
    return m;
  }
  function texture(w, h, draw) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    draw(c.getContext("2d"), w, h);
    const tex = new T.CanvasTexture(c);
    tex.colorSpace = T.SRGBColorSpace;
    tex.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    return tex;
  }
  const glow = texture(192, 192, (c, w, h) => {
    const g = c.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    g.addColorStop(0, "#fff");
    g.addColorStop(0.12, "#ffffffbd");
    g.addColorStop(0.39, "#ffffff49");
    g.addColorStop(1, "#ffffff00");
    c.fillStyle = g;
    c.fillRect(0, 0, w, h);
  });
  function flare(p, x, y, z, size, color = 0xff6a16, opacity = 0.82) {
    const m = new T.Sprite(
      new T.SpriteMaterial({
        map: glow,
        color,
        transparent: true,
        depthWrite: false,
        opacity,
        blending: T.AdditiveBlending,
      }),
    );
    m.scale.setScalar(size);
    m.position.set(x, y, z);
    p.add(m);
    return m;
  }
  scene.fog = new T.FogExp2(0xbecbcd, 0.0076);
  scene.add(new T.HemisphereLight(0xc1e9ff, 0x868786, 1.72));
  const sun = new T.DirectionalLight(0xffe2b8, 2.3);
  sun.position.set(60, 38, -72);
  scene.add(sun);
  const fill = new T.DirectionalLight(0xade0ff, 1.28);
  fill.position.set(-30, 14, 32);
  scene.add(fill);
  const sky = mesh(
    new T.SphereGeometry(390, 28, 14),
    new T.ShaderMaterial({
      side: T.BackSide,
      depthWrite: false,
      vertexShader:
        "varying vec3 p; void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
      // Analytic sky and distant high cloud. The same lighting is used in every run.
      fragmentShader: `
      varying vec3 p;
      float grain(vec2 p){
        vec3 a = fract(vec3(p.xyx) * vec3(.1031,.103,.0973));
        a += dot(a,a.yzx+33.33);
        return fract((a.x+a.y)*a.z);
      }
      float cloud(vec2 p) {
        vec2 i=floor(p), f=fract(p);
        f=f*f*(3.-2.*f);
        return mix(mix(grain(i),grain(i+vec2(1,0)),f.x),
                   mix(grain(i+vec2(0,1)),grain(i+vec2(1,1)),f.x),f.y);
      }
      void main(){
        vec3 d=normalize(p);
        float y=clamp(d.y,0.,1.);
        float q=distance(d,normalize(vec3(.525,.201,-1.)));
        vec3 horizon=mix(vec3(.75,.84,.88),vec3(1.,.75,.56),exp(-q*2.4));
        vec3 h=mix(horizon,vec3(.086,.28,.48),sqrt(y));
        vec2 uv=d.xz/max(.062,y)*vec2(1.35,4.8);
        float a=.54*cloud(uv)+.27*cloud(uv*2.1)+.12*cloud(uv*4.2)+.07*cloud(uv*8.3);
        h=mix(h,vec3(1.,.90,.82),.6*smoothstep(.51,.84,a));
        h+=vec3(1.,.58,.30)*(.35*exp(-q*4.)+.55*exp(-q*17.));
        h+=vec3(1.,.98,.89)*(1.-smoothstep(.024,.027,q));
        gl_FragColor=vec4(h,1.);
      }`,
    }),
  );
  // The mountains wrap around the reservoir. Each ridge is faceted in world
  // space, so it also holds up from the overhead and reverse viewpoints.
  function ridge(layer) {
    const p = [],
      colors = [],
      ix = [],
      nr = 18,
      steps = 380;
    const noise = (a, k) =>
      sin(6 * a + k * 3.1) * 0.32 +
      sin(13 * a - k * 1.7) * 0.21 +
      cos(31 * a + 2.56 * k) * 0.13 +
      sin(81 * a + 3 * k) * 0.061;
    for (let j = 0; j <= nr; j++) {
      const m = j / nr;
      for (let i = 0; i <= steps; i++) {
        const a = (i / steps) * tau,
          drift = 0.05 * sin(3 * a + 4 * m) + layer * 0.13,
          h =
            (layer === 0 ? 29 : layer === 1 ? 17 : 10) *
            (1 + noise(a + drift, layer)) *
            (0.55 + 0.5 * abs(sin(a * 1.84 + 0.12))),
          r =
            (layer === 0 ? 182 : layer === 1 ? 130 : 91) *
            (1 -
              0.38 * m +
              0.044 * sin(8 * a - 1.7 * m) +
              0.029 * noise(3 * a, m));
        const height =
          h * pow(1 - m, 1.33) -
          4 +
          (fixed() - 0.5) * (layer === 2 ? 1.5 : 3.3);
        p.push(
          sin(a) * r,
          height,
          -cos(a) * r - 35 - 21 * pow(Math.max(0, cos(a)), 4),
        );
        const snow = height > 19 + 3.9 * sin(a * 24 + m * 4) + fixed() * 3;
        let tone = snow
          ? C(0xebedf1)
          : C([0x556b82, 0x3d5965, 0x233f47][layer]);
        if (!snow && fixed() > 0.57) tone.lerp(C(0x8e6846), 0.24);
        tone.multiplyScalar(0.58 + fixed() * 0.64);
        colors.push(...tone.toArray());
        if (j && i) {
          const b = j * (steps + 1) + i;
          ix.push(b - steps - 2, b - 1, b, b - steps - 2, b, b - steps - 1);
        }
      }
    }
    const g = new T.BufferGeometry();
    g.setAttribute("position", new T.Float32BufferAttribute(p, 3));
    g.setAttribute("color", new T.Float32BufferAttribute(colors, 3));
    g.setIndex(ix);
    g.computeVertexNormals();
    mesh(
      g,
      new T.MeshLambertMaterial({
        side: T.DoubleSide,
        vertexColors: true,
        flatShading: true,
      }),
    );
  }
  for (let i = 0; i < 3; i++) ridge(i);
  const lake = mesh(
    new T.PlaneGeometry(580, 580),
    gloss(0x264e60, 120),
    0,
    -2.6,
    -38,
  );
  lake.rotation.x = -PI / 2;
  const wave = [];
  for (let i = 0; i < 1500; i++)
    wave.push([
      fixed() * 190 - 95,
      -2.59,
      fixed() * 235 - 151,
      0,
      (fixed() - 0.5) * 0.4,
    ]);
  markers([1, 0.001, 0.035], wave, matte(0x85a6a9));
  // Embankments follow the water instead of filling the lake with trees.
  for (const side of [-1, 1]) {
    const p = [],
      colors = [],
      ix = [];
    for (let k = 0; k <= 130; k++) {
      const z = 40 - k * 1.5,
        edge = 21 + 3 * sin(z * 0.126) + 1.2 * sin(z * 0.24);
      for (let j = 0; j < 16; j++) {
        const x = edge + j * 3;
        const high =
          -3 +
          Math.min(1, 0.37 * j) *
            (3.8 + 3 * sin(z * 0.062 + j * 0.24) + 1.6 * fixed()) +
          0.28 * j;
        p.push(side * x, high, z);
        colors.push(
          ...C(j < 3 ? 0x5b5860 : 0x244246)
            .multiplyScalar(0.45 + 0.65 * fixed())
            .toArray(),
        );
        if (j && k) {
          const b = k * 16 + j;
          ix.push(b - 17, b - 16, b, b, b - 1, b - 17);
        }
      }
    }
    const land = new T.BufferGeometry();
    land.setAttribute("position", new T.Float32BufferAttribute(p, 3));
    land.setAttribute("color", new T.Float32BufferAttribute(colors, 3));
    land.setIndex(ix);
    land.computeVertexNormals();
    mesh(
      land,
      new T.MeshLambertMaterial({
        side: T.DoubleSide,
        vertexColors: true,
        flatShading: true,
      }),
    );
  }
  const treeGeometry = new T.CylinderGeometry(0, 1, 1, 5);
  const trees = new T.InstancedMesh(treeGeometry, matte(0x254246), 3600);
  const tree = new T.Object3D();
  for (let i = 0; i < 1200; i++) {
    const side = fixed() < 0.5 ? -1 : 1;
    const z = fixed() * 180 - 137;
    const x = 26 + fixed() * 42,
      edge = 21 + 3 * sin(z * 0.126) + 1.2 * sin(z * 0.24);
    const j = (x - edge) / 3;
    const h = 1.5 + fixed() * 5.5;
    const y =
      -3 +
      Math.min(1, 0.37 * j) * (4 + 3 * sin(z * 0.062 + j * 0.24)) +
      0.28 * j;
    const tone = C(0xffffff).multiplyScalar(0.24 + 0.72 * fixed());
    for (let k = 0; k < 3; k++) {
      const r = h * (0.21 - 0.038 * k);
      tree.position.set(side * x, y + h * (0.24 + k * 0.25), z);
      tree.scale.set(r, 0.63 * h, r);
      tree.updateMatrix();
      trees.setMatrixAt(i * 3 + k, tree.matrix);
      trees.setColorAt(i * 3 + k, tone);
    }
  }
  scene.add(trees);
  // The deck has recessed channels, seams, non-slip panels and measured ticks.
  const runway = texture(1024, 1024, (c, w, h) => {
    c.fillStyle = "#344450";
    c.fillRect(0, 0, w, h);
    for (let i = 0; i < 12; i++)
      for (let j = 0; j < 6; j++) {
        const u = 45 + fixed() * 12;
        c.fillStyle = "rgb(" + u + "," + (u + 13) + "," + (u + 21) + ")";
        c.fillRect((i * w) / 12 + 1, (j * h) / 6 + 1, w / 12 - 2, h / 6 - 2);
        c.fillStyle = "#263137";
        for (const a of [5, w / 12 - 5])
          for (const b of [5, h / 6 - 5])
            c.fillRect((i * w) / 12 + a, (j * h) / 6 + b, 2, 2);
      }
    for (let i = 0; i < 42000; i++) {
      c.fillStyle = fixed() > 0.6 ? "#00000014" : "#ffffff09";
      c.fillRect(fixed() * w, fixed() * h, 1 + fixed() * 2, fixed() * 6);
    }
    for (const s of [-1, 1]) {
      const edge = w / 2 + s * 455;
      c.fillStyle = "#18272e";
      c.fillRect(edge - 17, 0, 34, h);
      c.fillStyle = "#bfccc9";
      c.fillRect(w / 2 + s * 385, 0, 2, h);
      c.fillStyle = "#ed6630";
      c.fillRect(edge - s * 45, 0, 6, h);
      for (let t = 0; t < h; t += 32) {
        c.fillStyle = "#a0acb0";
        c.fillRect(edge - 9, t, 18, 2);
        c.fillStyle = "#d5dbd4";
        c.fillRect(w / 2 + s * 340, t, t % 128 === 0 ? 13 : 6, 2);
      }
    }
    c.fillStyle = "#b8c6c2";
    for (let j = 0; j < 8; j++) c.fillRect(w / 2 - 1, 128 * j, 2, 52);
  });
  runway.wrapT = T.RepeatWrapping;
  runway.repeat.set(1, 9);
  const deck = mesh(
    new T.PlaneGeometry(13, 117),
    new T.MeshLambertMaterial({ map: runway }),
    0,
    0,
    -40,
  );
  deck.rotation.x = -PI / 2;
  box(0, -0.44, -40, 13, 0.85, 117, coal);
  const posts = [],
    bars = [],
    lights = [];
  for (const side of [-1, 1]) {
    box(6.38 * side, 0.035, -40, 0.2, 0.18, 117, silver);
    box(6.44 * side, 0.14, -40, 0.045, 0.028, 117, ice);
    for (let k = 0; k < 37; k++) {
      const z = 15 - k * 3;
      posts.push([side * 6.18, 0.425, z]);
      bars.push([side * 6.18, 0.52, z]);
      lights.push([side * 6.2, 0.89, z]);
    }
  }
  markers([0.095, 0.91, 0.11], posts, black);
  markers([0.11, 0.52, 0.123], bars, hazard);
  markers([0.1, 0.07, 0.12], lights, pearl);
  for (let k = 0; k < 10; k++) {
    box(0, -1.65, 12 - 11 * k, 8, 2.4, 1.1, steel);
    for (const side of [-1, 1]) {
      const x = side * (11 + fixed() * 7),
        z = 12 - 11 * k,
        h = 2.8 + fixed() * 2;
      box(x, -2 + h / 2, z, 0.33, h, 0.34, dark);
      box(x, h - 1.7, z, 1.3, 0.5, 1.3, silver);
      box(x, h - 1.4, z, 1.32, 0.09, 1.32, hot);
      flare(scene, x, h - 1.37, z, 1.8);
      const blade = box(x, h - 1, z, 0.05, 1.1, 0.08, coal);
      blade.rotation.z = 0.25;
    }
  }

  const gateMeshes = [],
    halo = light(0xffb25b);
  for (let i = 0; i < 9; i++) {
    const hoop = group(),
      rim = group(hoop);
    const tube = (r, w, d, mat, z = 0) =>
      mesh(new T.TorusGeometry(r, w, 8, d), mat, 0, 0, z, rim);
    tube(1.095, 0.094, 64, steel);
    tube(1.018, 0.024, 72, halo, 0.035);
    tube(1.097, 0.049, 72, hazard, 0.067);
    const face = mesh(
      new T.RingGeometry(1.035, 1.094, 88),
      new T.MeshBasicMaterial({ color: 0xff712b, side: T.DoubleSide }),
      0,
      0,
      0.118,
      rim,
    );
    const ticks = [],
      rays = [];
    for (let j = 0; j < 48; j++) {
      const angle = (j / 48) * tau;
      if (j % 6 === 0)
        ticks.push([sin(angle) * 1.105, cos(angle) * 1.105, 0.099, -angle]);
      else if (j % 3 === 0)
        rays.push([sin(angle) * 1.074, cos(angle) * 1.074, 0.125, -angle]);
    }
    markers([0.135, 0.16, 0.095], ticks, black, rim);
    markers([0.047, 0.037, 0.018], rays, pearl, rim);
    for (let j = 0; j < 4; j++) {
      const a = (j * tau) / 4;
      const plate = mesh(
        new T.RingGeometry(1.102, 1.18, 16, 1, a + 0.1, 0.67),
        white,
        0,
        0,
        0.1,
        rim,
      );
      plate.material.side = T.DoubleSide;
    }
    let sparks = [];
    for (const s of [-1, 1]) {
      box(s * 1.16, 0, 0, 0.16, 0.36, 0.21, steel, rim);
      box(s * 1.18, 0, 0.117, 0.11, 0.28, 0.04, hot, rim);
      sparks.push(flare(rim, s * 1.145, 0, 0.15, 0.78));
    }
    const branch = box(0, 0, 0, 0.112, 1, 0.11, black, hoop),
      lamp = box(0, 0, 0.056, 0.035, 1, 0.016, hot, hoop);
    const base = box(0, 0, 0, 0.62, 0.15, 0.53, coal, hoop);
    box(0, 0.08, 0, 0.72, 0.04, 0.596, hazard, hoop);
    const label = texture(160, 78, (c) => {
      c.fillStyle = "#142533";
      c.fillRect(0, 0, 160, 78);
      c.fillStyle = "#ff6b29";
      c.fillRect(0, 0, 7, 78);
      c.font = "bold 62px sans-serif";
      c.fillStyle = "white";
      c.textAlign = "center";
      c.fillText("0" + (i + 1), 80, 61);
    });
    const number = mesh(
      new T.PlaneGeometry(0.61, 0.295),
      new T.MeshBasicMaterial({ map: label, side: T.DoubleSide }),
      0,
      1.245,
      0.101,
      rim,
    );
    gateMeshes.push({ hoop, rim, face, lamp, branch, sparks, number, base });
  }
  const craft = group(),
    rotor = [];
  const pear = (x, y, z, a, b, c, mat, parent = craft) => {
    const m = mesh(ball, mat, x, y, z, parent);
    m.scale.set(a, b, c);
    return m;
  };
  const hull = box(0, 0.016, 0, 0.111, 0.065, 0.231, black, craft);
  hull.rotation.x = 0.025;
  pear(0, 0.048, -0.012, 0.065, 0.037, 0.129, white);
  pear(0, 0.057, -0.02, 0.052, 0.036, 0.102, hazard);
  box(0, 0.087, -0.01, 0.027, 0.011, 0.135, white, craft);
  box(0, 0.026, 0.12, 0.097, 0.044, 0.015, dark, craft);
  box(0, 0.033, 0.13, 0.087, 0.01, 0.009, hot, craft);
  flare(craft, 0, 0.034, 0.139, 0.134, 0xff4515);
  for (let i = 0; i < 5; i++)
    box(-0.031 + i * 0.0155, 0.015, 0.13, 0.007, 0.021, 0.004, silver, craft);
  for (const a of [-1, 1])
    for (const b of [-1, 1]) {
      const x = a * 0.121,
        z = b * 0.121;
      let arm = box(x * 0.55, 0.006, z * 0.56, 0.15, 0.023, 0.029, coal, craft);
      arm.rotation.y = (-a * b * PI) / 4;
      let strip = box(
        x * 0.62,
        0.02,
        z * 0.62,
        0.096,
        0.006,
        0.012,
        a < 0 ? white : hazard,
        craft,
      );
      strip.rotation.y = arm.rotation.y;
      const can = (r, h, y, mat) =>
        mesh(new T.CylinderGeometry(r, r, h, 22), mat, x, y, z, craft);
      can(0.024, 0.055, 0.014, black);
      can(0.027, 0.015, 0.022, silver);
      can(0.027, 0.004, 0.019, b < 0 ? ice : hot);
      can(0.018, 0.01, 0.045, steel);
      can(0.012, 0.012, 0.064, black);
      const hub = group(craft);
      hub.position.set(x, 0.054, z);
      for (let i = 0; i < 3; i++) {
        const ang = (i * tau) / 3;
        const blade = pear(
          0.058 * cos(ang),
          0,
          0.058 * sin(ang),
          0.049,
          0.002,
          0.011,
          black,
          hub,
        );
        blade.rotation.y = -ang;
      }
      const blur = mesh(
        new T.RingGeometry(0.013, 0.108, 40),
        new T.MeshBasicMaterial({
          color: 0xc0e7ff,
          opacity: 0.22,
          transparent: true,
          depthWrite: false,
          side: T.DoubleSide,
        }),
        0,
        0.002,
        0,
        hub,
      );
      blur.rotation.x = PI / 2;
      rotor.push({ hub, blur, sign: a * b });
      if (b > 0) {
        let foot = box(
          x * 0.77,
          -0.034,
          z * 0.66,
          0.012,
          0.071,
          0.015,
          steel,
          craft,
        );
        foot.rotation.z = a * 0.4;
        box(a * 0.04, 0.061, z * 0.89, 0.014, 0.04, 0.013, black, craft);
        flare(craft, x, 0.026, z + 0.017, 0.077, 0xff6029);
      }
    }
  box(0, 0.009, -0.128, 0.057, 0.045, 0.05, steel, craft);
  pear(0, 0.012, -0.153, 0.022, 0.022, 0.015, black);
  const trace = mesh(new T.BufferGeometry(), light(0xff7030));
  const tracer = mesh(new T.BufferGeometry(), light(0xb1ebef));
  const floorGuide = new T.Line(
    new T.BufferGeometry(),
    new T.LineBasicMaterial({
      color: 0xffcf9b,
      transparent: true,
      opacity: 0.55,
    }),
  );
  scene.add(floorGuide);
  const framePos = (d, i) => V(-d[10 * i + 1], d[10 * i + 2], -d[10 * i]);
  const frameQuat = (d, i) =>
    new T.Quaternion(
      -d[10 * i + 8],
      d[10 * i + 9],
      -d[10 * i + 7],
      d[10 * i + 6],
    ).normalize();
  let flight, gates, frames, segments, arc;
  function buildTrail(m, d, thickness) {
    m.geometry.dispose();
    if (!d) {
      m.visible = false;
      return;
    }
    const pts = [V(0, 4, 0)];
    for (let i = 0; i < d.length / 10; i += 3) pts.push(framePos(d, i));
    pts.push(framePos(d, d.length / 10 - 1));
    const curve = new T.CatmullRomCurve3(pts);
    segments = 384;
    m.geometry = new T.TubeGeometry(curve, segments, thickness, 5, false);
    m.visible = true;
  }
  function set(g, trial, reference) {
    gates = g;
    flight = trial;
    frames = flight.frames;
    gateMeshes.forEach(({ hoop, rim, branch, lamp }, i) => {
      const [x, y, z, r] = g[i];
      hoop.position.set(-y, 0, -x);
      rim.scale.setScalar(r);
      rim.position.y = z;
      const len = z - r * 1.05;
      branch.scale.y = lamp.scale.y = len;
      branch.position.y = lamp.position.y = len * 0.5;
    });
    arc = new Float32Array(frames.length / 10);
    for (let i = 1; i < arc.length; i++) {
      arc[i] =
        arc[i - 1] + framePos(frames, i).distanceTo(framePos(frames, i - 1));
    }
    buildTrail(trace, frames, 0.018);
    buildTrail(tracer, reference?.frames, 0.013);
    const points = [V(0, 0.021, 0), ...g.map(([x, y]) => V(-y, 0.021, -x))];
    floorGuide.geometry.dispose();
    floorGuide.geometry = new T.BufferGeometry().setFromPoints(
      new T.CatmullRomCurve3(points).getPoints(230),
    );
  }
  let W = 1,
    H = 1;
  function resize() {
    const { width, height } = canvas.getBoundingClientRect();
    W = Math.max(1, Math.round(width));
    H = Math.max(1, Math.round(height));
    renderer.setPixelRatio(
      min(1.5, devicePixelRatio, Math.sqrt(1890000 / W / H)),
    );
    renderer.setSize(W, H, false);
    camera.aspect = W / H;
    camera.updateProjectionMatrix();
  }
  function render(time, view, done, running, ghost) {
    if (!flight) return;
    const sample = max(0, min(frames.length / 10 - 1, time / dt - 1));
    const k = Math.floor(sample),
      j = min(k + 1, frames.length / 10 - 1);
    const position = framePos(frames, k).lerp(framePos(frames, j), sample - k),
      attitude = frameQuat(frames, k).slerp(frameQuat(frames, j), sample - k);
    craft.position.copy(position);
    craft.quaternion.copy(attitude);
    craft.visible = view !== "fpv";
    for (const r of rotor) {
      r.hub.rotation.y = time * 65 * r.sign;
      r.blur.material.opacity = running ? 0.26 : 0.085;
    }
    gateMeshes.forEach(({ face, sparks }, i) => {
      face.material.color.set(
        i < done ? 0x6af7d5 : i === done ? 0xff8c36 : 0xff6525,
      );
      sparks.forEach((s) => (s.material.opacity = i === done ? 0.93 : 0.36));
    });
    const progress = (arc[k] + (arc[j] - arc[k]) * (sample - k)) / arc.at(-1),
      count = Math.floor(progress * segments);
    trace.geometry.setDrawRange(0, count * 30);
    trace.visible = view !== "fpv";
    trace.material.color.set(view === "wide" ? 0xff6928 : 0xff813c);
    tracer.visible = ghost && view === "wide";
    const aspect = camera.aspect;
    camera.up.set(0, 1, 0);
    if (view === "wide") {
      const mid = -gates[8][0] * 0.5;
      const pull = ((gates[8][0] + 13) / min(2.5, aspect)) * 0.96;
      camera.position.set(-pull * 0.73, pull * 0.62 + 6, mid + pull * 0.12);
      camera.fov = 58;
      camera.lookAt(0, 2, mid);
      craft.scale.setScalar(3.2);
    } else if (view === "fpv") {
      camera.fov = aspect < 1 ? 98 : 76;
      camera.up.applyQuaternion(attitude);
      camera.position.copy(position);
      camera.lookAt(
        position.clone().add(V(0, 0.13, -1).applyQuaternion(attitude)),
      );
    } else {
      craft.scale.setScalar(1);
      const close = aspect < 1 ? 1.39 : 1.03;
      const velocity = V(
        -frames[10 * k + 4],
        frames[10 * k + 5],
        -frames[10 * k + 3],
      );
      const ahead = framePos(frames, min(k + 32, frames.length / 10 - 1));
      const direction = ahead.sub(position);
      direction.y *= 0.25;
      direction.z = min(-1, direction.z);
      direction.normalize();
      const back = direction.clone().multiplyScalar(-close);
      camera.position.copy(position).add(back);
      camera.position.x += 0.16;
      camera.position.y += aspect < 1 ? 0.45 : 0.325;
      const focus = position.clone().addScaledVector(direction, 0.95);
      focus.x += 0.02;
      focus.y += 0.13 + Math.max(-0.05, Math.min(0.06, velocity.y * 0.025));
      camera.fov = aspect < 1 ? 68 : 51;
      camera.lookAt(focus);
    }
    sky.position.copy(camera.position);
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  }
  return { set, resize, render };
}
