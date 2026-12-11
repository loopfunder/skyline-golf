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
  const bud = new THREE.SphereGeometry(0.5, 8, 6);
  // Always leave the 12 x 16 m playing envelope clear. Timber runs underneath the course.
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
        place(opal, side * 7.65, y - 0.2, z, 0.127, 0.155, 0.127, 0, 0, bud);
      }
    }
  }
  return finish();
}
