import * as THREE from '../vendor/three.mjs';

// Batch repeated details by material and geometry. Dimensions and pivots are in metres.
function atelier() {
  const root = new THREE.Group();
  const batches = new Map();
  const transform = new THREE.Object3D();
  const cube = new THREE.BoxGeometry();
  function place(material, x, y, z, w, h, d, yaw = 0, roll = 0, geometry = cube, pitch = 0) {
    if (!batches.has(material)) batches.set(material, new Map());
    const shapes = batches.get(material);
    if (!shapes.has(geometry)) shapes.set(geometry, []);
    transform.position.set(x, y, z);
    transform.rotation.set(pitch, yaw, roll, 'YXZ');
    transform.scale.set(w, h, d);
    transform.updateMatrix();
    shapes.get(geometry).push(transform.matrix.clone());
  }
  function finish() {
    for (const [mat, shapes] of batches) {
      for (const [geo, matrices] of shapes) {
        const batch = new THREE.InstancedMesh(geo, mat, matrices.length);
        matrices.forEach((matrix, index) => batch.setMatrixAt(index, matrix));
        batch.receiveShadow = !mat.isMeshBasicMaterial;
        batch.castShadow = !!mat.userData.casts;
        root.add(batch);
      }
    }
    return root;
  }
  const surface = (color, metalness = 0.06, roughness = 0.68, casts = false) =>
    new THREE.MeshStandardMaterial({ color, metalness, roughness, userData: { casts } });
  const luminous = (color) => new THREE.MeshBasicMaterial({ color, toneMapped: false });
  return { root, place, finish, surface, luminous };
}

export function buildScenery() {
  const { place, finish, surface, luminous } = atelier();
  const bronze = surface(0x6e4432, 0.6, 0.32);
  const baluster = surface(0x142d37, 0.45, 0.42, true);
  const oak = surface(0xaa7044);
  const planter = surface(0x315554, 0.26, 0.46, true);
  const leaf = surface(0x38663e, 0.02, 0.7, true);
  const sage = surface(0x739650);
  const opal = luminous(0xffedb5);
  const glass = spill(0xffcb61, 0.45);
  const floorLight = spill(0xffac4f, 0.25);
  const bloom = new THREE.PlaneGeometry(1, 1);
  const lavender = surface(0xad88cc, 0.01, 0.72);
  lavender.name = 'lavender';
  const timber = surface(0x9b5333);
  const terracotta = surface(0xb45e44);
  const bud = new THREE.SphereGeometry(0.5, 8, 6);
  // Oil-finished boards with a different cut at every fourth seam.
  if (typeof document !== 'undefined') {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 1024;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#f4e2ce';
    ctx.fillRect(0, 0, 128, 1024);
    for (let j = 0; j < 110; j++) {
      ctx.strokeStyle = j % 3 ? 'rgba(94,56,25,.19)' : 'rgba(245,220,194,.5)';
      ctx.lineWidth = 1 + (j % 3);
      ctx.beginPath();
      const x = (j * 31) % 128;
      ctx.moveTo(x, -2);
      ctx.bezierCurveTo(x + 15 * Math.sin(j), 320, x + 8 * Math.cos(j), 680, x, 1024);
      ctx.stroke();
    }
    for (let i = 0; i < 8; i++) {
      ctx.fillStyle = '#643e2c';
      ctx.fillRect(0, i * 128, 128, 1.6);
      for (const x of [17, 111]) {
        ctx.fillStyle = '#7d6552';
        ctx.fillRect(x, i * 128 + 4, 4, 2);
      }
    }
    oak.map = new THREE.CanvasTexture(c);
    oak.map.colorSpace = THREE.SRGBColorSpace;
    oak.map.anisotropy = 4;
  }
  // The timber runs beneath the course. fitBounds keeps taller fixtures outside it.
  for (let i = 0; i < 79; i++) place(oak, (i - 39) * 0.2, -0.228, 0, 0.194, 0.018, 19.4);
  for (const side of [-1, 1]) {
    for (const cross of [true, false]) {
      const a = cross ? 0 : Math.PI / 2;
      const rail = (mat, u, y, w, h, d, roll, geo) =>
        place(mat, cross ? u : side * 7.65, y, cross ? side * 9.44 : -u, w, h, d, a, roll, geo);
      const len = cross ? 15.3 : 18.88;
      for (const y of [0.04, 0.29, 0.58]) rail(y === 0.58 ? bronze : baluster, 0, y, len, 0.045, 0.06);
      for (let j = -8; j <= 8; j++) {
        rail(baluster, (j * len) / 16, 0.19, 0.065, 0.81, 0.065);
        if (j % 2 === 0) rail(opal, (j * len) / 16, 0.66, 0.108, 0.125, 0.108, 0, bud);
      }
    }
    for (let j = -2; j <= 2; j++) {
      const x = side * 7,
        z = j * 3.75;
      place(floorLight, side * 6.56, -0.215, z, 0.94, 2.35, 1, 0, 0, bloom, -Math.PI / 2);
      for (let t = 0; t < 5; t++) {
        place(timber, x, 0.03, z + (t - 2) * 0.52, 0.95, 0.47, 0.045);
        for (const dir of [-1, 1]) place(bronze, x + dir * 0.37, -0.16, z + (t - 2) * 0.52, 0.11, 0.12, 0.09);
      }
      for (let k = 0; k < 24; k++) {
        const a = k * 0.43,
          tx = x + 0.28 * Math.cos(k * 4),
          tz = z + Math.sin(a) * 1.13;
        const h = 0.39 + Math.sin(8 * k + j) * 0.135;
        place(leaf, tx, 0.32 + h * 0.5, tz, 0.016, h, 0.016, 0, 0);
        place(
          k % 4 ? lavender : terracotta,
          tx,
          0.34 + h,
          tz,
          0.084,
          0.25,
          0.085,
          k,
          0.31 * Math.sin(k),
          bud,
        );
      }
      place(planter, x, 0.041, z, 0.92, 0.52, 2.7);
      place(bronze, x, 0.312, z, 0.95, 0.04, 2.73);
      for (let k = 0; k < 13; k++) {
        const h = 0.22 + 0.38 * (1 + Math.cos(k * 9 + j)) * 0.5;
        place(
          k % 3 ? leaf : sage,
          x + 0.23 * Math.sin(k * 13),
          0.27 + h * 0.4,
          z + 1.13 - k * 0.19,
          0.36,
          h,
          0.4,
          0,
          Math.sin(k) * 0.7,
          bud,
        );
      }
    }
    // A pair of tensioned festoon cables with warm opal bulbs.
    for (const z of [-9.44, 0, 9.44]) place(baluster, side * 7.65, 1.28, z, 0.07, 3, 0.07);
    for (let k = 0; k < 32; k++) {
      const u = ((k % 16) + 0.5) / 16,
        z = -9.44 + (k + 0.5) * 0.59,
        y = 2.74 - 2.24 * u * (1 - u);
      place(
        baluster,
        side * 7.65,
        y,
        z,
        0.023,
        0.023,
        0.61,
        0,
        0,
        undefined,
        Math.atan(((1 - 2 * u) * 2.24) / 9.44),
      );
      if (k % 2) {
        place(bronze, side * 7.65, y - 0.074, z, 0.05, 0.15, 0.05);
        place(glass, side * 7.65, y - 0.2, z, 0.93, 0.93, 1, -side * 0.81, 0, bloom);
        place(opal, side * 7.65, y - 0.2, z, 0.127, 0.155, 0.127, 0, 0, bud);
      }
    }
  }
  // A pair of art deco seating bays beyond the far end of the playable roof.
  for (const sign of [-1, 1]) {
    const x = sign * 5.06;
    for (let j = -2; j <= 2; j++) place(timber, x, 0.32, 8.96 + j * 0.104, 2, 0.068, 0.094);
    for (let j = 0; j < 3; j++)
      place(timber, x, 0.57 + j * 0.14, 9.24, 2, 0.12, 0.052, 0, 0, undefined, 0.12);
    for (const side of [-1, 1]) {
      place(baluster, x + side * 0.82, 0.08, 8.96, 0.097, 0.58, 0.51);
      place(baluster, x + side * 0.82, 0.62, 9.24, 0.078, 0.7, 0.08);
    }
  }
  const root = finish();
  // Include the farthest reach of a tilted leaf and the front of a bench.
  // Give the model 10 cm of clearance on either axis while keeping the
  // fixture heights, playing surface and physics in their original units.
  const planterEdge = 7 - 0.23 - Math.hypot(0.36, 0.6) / 2;
  const benchEdge = 8.96 - 0.51 / 2;
  root.userData.fitBounds = (bounds) => {
    const x = Math.max(Math.abs(bounds.min.x), Math.abs(bounds.max.x));
    const z = Math.max(Math.abs(bounds.min.z), Math.abs(bounds.max.z));
    root.scale.set(
      Math.max(1, (x + 0.1) / planterEdge),
      1,
      Math.max(1, (z + 0.1) / benchEdge),
    );
  };
  root.userData.blueHour = (on) => {
    glass.opacity = on ? 0.79 : 0.45;
    floorLight.opacity = on ? 0.58 : 0.25;
    lavender.emissive.setHex(on ? 0x34204c : 0);
  };
  return root;
}

// Soft falloff cards are instanced along with the fixtures. No full-frame postprocessing.
function spill(color, opacity) {
  const mat = new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    toneMapped: false,
  });
  if (typeof document === 'undefined') return mat;
  const c = document.createElement('canvas');
  c.width = c.height = 96;
  const ctx = c.getContext('2d');
  const falloff = ctx.createRadialGradient(48, 48, 0, 48, 48, 48);
  falloff.addColorStop(0, 'white');
  falloff.addColorStop(0.18, 'rgba(255,255,255,.58)');
  falloff.addColorStop(0.5, 'rgba(255,255,255,.18)');
  falloff.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = falloff;
  ctx.fillRect(0, 0, 96, 96);
  mat.map = new THREE.CanvasTexture(c);
  return mat;
}
