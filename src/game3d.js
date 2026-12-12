// Interactive Three.js 3D viewport + drag-to-aim putting controller for Skyline Rooftop Mini-Golf.
import { buildScenery } from './scenery.js';
import * as THREE from '../vendor/three.mjs';
import { applyModelTextures, disposeModel, loadPartModel, modelTextureBytes } from './gltf-loader.js';
import { detectBrowserDevice, renderCaps } from './gpu-budget.js';
import { overheadHeight } from './camera-fit.js';
import {
  BALL_RADIUS,
  FIXED_DT,
  MAX_PUTT_POWER,
  MIN_PUTT_POWER,
  simulateShot,
  stepBall,
} from './golf-physics.mjs';

// Flat putting green over a hole's walls, shown when its model cannot be loaded (refused by the
// glTF policy, malformed or unreachable) so the course still reads and stays playable.
export function createHolePlaceholder(hole) {
  const xs = [];
  const zs = [];
  for (const w of hole?.walls ?? []) { xs.push(w[0], w[2]); zs.push(w[1], w[3]); }
  for (const p of [hole?.tee, hole?.cup]) if (Array.isArray(p)) { xs.push(p[0]); zs.push(p[1]); }
  const finite = (list, fallback) => (list.filter(Number.isFinite).length ? list.filter(Number.isFinite) : fallback);
  const x = finite(xs, [-4, 4]);
  const z = finite(zs, [-8, 8]);
  const minX = Math.min(...x) - 0.3;
  const maxX = Math.max(...x) + 0.3;
  const minZ = Math.min(...z) - 0.3;
  const maxZ = Math.max(...z) + 0.3;
  const group = new THREE.Group();
  group.name = 'hole-placeholder';
  const green = new THREE.Mesh(
    new THREE.BoxGeometry(maxX - minX, 0.08, maxZ - minZ),
    new THREE.MeshStandardMaterial({ color: '#3f7d4e', roughness: 0.9, metalness: 0 }),
  );
  green.position.set((minX + maxX) / 2, 0.04, (minZ + maxZ) / 2);
  green.receiveShadow = true;
  group.add(green);
  return group;
}

function buildSkylineEnvironment(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x5b89b8);

  // Sky zenith dome gradient via stacked hemisphere bands for rich golden-afternoon IBL
  const skyDome = new THREE.Mesh(
    new THREE.SphereGeometry(28, 24, 16),
    new THREE.ShaderMaterial({
      uniforms: {
        uZenith: { value: new THREE.Color(0x2e64a6) },
        uMidSky: { value: new THREE.Color(0x88b4dc) },
        uHorizon: { value: new THREE.Color(0xf8cfa0) },
        uGround: { value: new THREE.Color(0x4b535e) },
      },
      vertexShader: `
        varying vec3 vDir;
        void main() {
          vDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uZenith;
        uniform vec3 uMidSky;
        uniform vec3 uHorizon;
        uniform vec3 uGround;
        varying vec3 vDir;
        void main() {
          float y = vDir.y;
          vec3 col;
          if (y >= 0.0) {
            vec3 low = mix(uHorizon, uMidSky, smoothstep(0.0, 0.32, y));
            col = mix(low, uZenith, smoothstep(0.28, 0.9, y));
          } else {
            col = mix(uHorizon * 0.72, uGround, smoothstep(0.0, 0.45, -y));
          }
          gl_FragColor = vec4(col, 1.0);
        }
      `,
      side: THREE.BackSide,
    }),
  );
  envScene.add(skyDome);

  // Warm golden-afternoon solar disc + soft halo for crisp glossy specular reflections
  const sunDisc = new THREE.Mesh(
    new THREE.SphereGeometry(2.2, 16, 12),
    new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(6.2, 4.9, 3.2) }),
  );
  sunDisc.position.set(14, 13, 10);
  envScene.add(sunDisc);

  const cloudFill = new THREE.Mesh(
    new THREE.PlaneGeometry(24, 9),
    new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(1.85, 1.65, 1.4), side: THREE.DoubleSide }),
  );
  cloudFill.position.set(-14, 8, -10);
  cloudFill.lookAt(0, 0, 0);
  envScene.add(cloudFill);

  const rt = pmrem.fromScene(envScene, 0.04);
  envScene.traverse((obj) => {
    if (obj.isMesh) {
      obj.geometry?.dispose();
      obj.material?.dispose();
    }
  });
  pmrem.dispose();
  return rt;
}

function createSkyDome(sunDir) {
  return new THREE.Mesh(
    new THREE.SphereGeometry(165, 32, 24),
    new THREE.ShaderMaterial({
      uniforms: {
        uSunDir: { value: new THREE.Vector3(-.54, .115, -.95).normalize() },
        uNight: {value:0},
        uZenith: { value: new THREE.Color('#214772') },
        uMidSky: { value: new THREE.Color('#908ba9') },
        uHorizon: { value: new THREE.Color('#ffc189') },
        uBelow: { value: new THREE.Color('#796578') },
        uSunGlow: { value: new THREE.Color('#ffdfa4') },
      },
      vertexShader: `
        varying vec3 vWorldDir;
        void main() {
          vWorldDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uSunDir;
        uniform vec3 uZenith;
        uniform vec3 uMidSky;
        uniform vec3 uHorizon;
        uniform vec3 uBelow;
        uniform float uNight;
        uniform vec3 uSunGlow;
        float hash21(vec2 p) {
          vec3 a=fract(vec3(p.xyx)*.1031);
          a+=dot(a,a.yzx+33.33);
          return fract((a.x+a.y)*a.z);
        }
        float cloud(vec2 p) {
          vec2 base=floor(p), t=fract(p);
          t=t*t*(3.-2.*t);
          return mix(mix(hash21(base),hash21(base+vec2(1,0)),t.x),
                     mix(hash21(base+vec2(0,1)),hash21(base+vec2(1)),t.x),t.y);
        }
        varying vec3 vWorldDir;
        void main() {
          vec3 d = normalize(vWorldDir);
          float y = d.y;
          vec3 col;
          if (y >= 0.0) {
            vec3 lower = mix(uHorizon, uMidSky, smoothstep(0.0, 0.34, y));
            col = mix(lower, uZenith, smoothstep(0.24, 0.88, y));
          } else {
            col = mix(uHorizon * 0.72, uBelow, smoothstep(0.0, 0.38, -y));
          }
          vec2 uv=d.xz/max(.028,d.y+.024);
          float haze=cloud(uv*1.4)+cloud(uv*3.4)*.48+cloud(uv*9.)*.18;
          col=mix(col,mix(vec3(1.,.37,.21),vec3(.15,.1,.25),uNight),
             .34*smoothstep(.39,1.22,haze)*smoothstep(.0,.11,y));
          vec2 star=vec2(atan(d.x,d.z)*117.,d.y*114.);
          col+=vec3(.7,.86,1.)*uNight*step(.984,hash21(floor(star)))*(1.-smoothstep(.02,.15,length(fract(star)-.5)));
          float sunAmt = max(dot(d, uSunDir), 0.0);
          col += uSunGlow * (pow(sunAmt, 10.0) * 0.28 + pow(sunAmt, 96.0) * 0.72);
          col += uSunGlow * (pow(sunAmt, 440.) + 4. * smoothstep(.9988,.999,sunAmt));
          gl_FragColor = vec4(col, 1.0);
          #include <colorspace_fragment>
        }
      `,
      side: THREE.BackSide,
      depthWrite: false,
    }),
  );
}

function createContactShadowTexture() {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 64;
  const ctx = c.getContext('2d');
  if (!ctx) return null;
  const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
  g.addColorStop(0.0, 'rgba(12, 20, 26, 0.56)');
  g.addColorStop(0.45, 'rgba(12, 20, 26, 0.28)');
  g.addColorStop(1.0, 'rgba(12, 20, 26, 0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

function createFacadeTexture(lights=false) {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 256;
  const ctx = c.getContext('2d');
  if (!ctx) return null;
  ctx.fillStyle = lights ? '#000000' : '#324258';
  ctx.fillRect(0, 0, 128, 256);
  for (let row = 0; row < 28; row++) {
    const y = 6 + row * 9;
    ctx.fillStyle = row % 4 === 0 ? 'rgba(24, 34, 48, 0.55)' : 'rgba(195, 212, 228, 0.18)';
    if (!lights) ctx.fillRect(6, y, 116, 4);
    for (let col = 0; col < 6; col++) {
      const seed=Math.abs(Math.sin(row*42.14+col*81.64)*4231)%1;
      if(!lights){ctx.fillStyle=seed>.48?'#213349':'#516078';ctx.fillRect(8+col*19,y-1,14,6)}
      if (seed > .69) {
        ctx.fillStyle = '#ffda91';
        ctx.fillRect(10 + col * 19, y, 13, 4);
      }
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  return tex;
}

export function createGolfGame3D({ host, audio, onStroke, onSink, onStatus, onPower }) {
  const scene = new THREE.Scene();
  const terrace=buildScenery();
  scene.add(terrace);
  scene.background = new THREE.Color('#c8baa8');
  scene.fog = new THREE.Fog('#f3ad8c', 18, 116);

  const camera = new THREE.PerspectiveCamera(46, Math.max(1, host.clientWidth) / Math.max(1, host.clientHeight), 0.1, 220);
  camera.position.set(0, 10.5, 14.5);

  const caps = renderCaps(detectBrowserDevice());
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(caps.pixelRatio);
  renderer.setSize(Math.max(1, host.clientWidth), Math.max(1, host.clientHeight));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  host.appendChild(renderer.domElement);

  const envRT = buildSkylineEnvironment(renderer);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 0.79;

  // Golden-afternoon rooftop sunlight + cool sky hemisphere fill + sky rim
  const hemi = new THREE.HemisphereLight('#b8dbfa', '#4f473e', 0.78);
  scene.add(hemi);

  const sun = new THREE.DirectionalLight('#ffe3b3', 3.55);
  sun.position.set(-19, 15, -17);
  sun.castShadow = true;
  sun.shadow.mapSize.set(caps.shadowMapSize, caps.shadowMapSize);
  sun.shadow.camera.near = 4;
  sun.shadow.camera.far = 62;
  sun.shadow.camera.left = -15;
  sun.shadow.camera.right = 15;
  sun.shadow.camera.top = 15;
  sun.shadow.camera.bottom = -15;
  sun.shadow.bias = -0.0003;
  sun.shadow.normalBias = 0.025;
  sun.shadow.radius = caps.softShadows ? 2.5 : 1;
  scene.add(sun);

  const rimLight = new THREE.DirectionalLight('#8ec0f2', 0.55);
  rimLight.position.set(-16, 11, -14);
  scene.add(rimLight);

  // Golden-afternoon sky dome backdrop
  const skyDome = createSkyDome(sun.position);
  scene.add(skyDome);

  // Layered distant city skyline silhouettes perched around the rooftop terrace
  const skylineGroup = new THREE.Group();
  const facadeTex = createFacadeTexture();
  const midTowerMat = new THREE.MeshStandardMaterial({
    color: '#a5bfd7',
    map: facadeTex,
    roughness: 0.72,
    metalness: 0.18,
    envMapIntensity: 0.85,
  });
  const farTowerMat = new THREE.MeshStandardMaterial({
    color: '#596582', map: facadeTex,
    roughness: 0.88,
    metalness: 0.08,
    envMapIntensity: 0.5,
  });
  const crownMat = new THREE.MeshStandardMaterial({
    color: '#8f98a3',
    roughness: 0.52,
    metalness: 0.35,
  });
  const warmBeaconMat = new THREE.MeshBasicMaterial({ color: '#ffe1a8' });

  // Inner mid-distance towers with architectural setbacks & rooftop mechanical crowns
  const innerRing = 40;
  for (let i = 0; i < innerRing; i++) {
    const a = (i / innerRing) * Math.PI * 2 + 0.08;
    const dist = 33 + (i % 4) * 7.5;
    const h = 17 + ((i * 13) % 24);
    const w = 4.2 + (i % 3) * 1.9;
    const d = 4.0 + ((i + 1) % 3) * 1.6;
    const baseY = -28;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), midTowerMat);
    mesh.position.set(Math.cos(a) * dist, baseY + h * 0.5, Math.sin(a) * dist);
    mesh.rotation.y = -a + ((i % 3) - 1) * 0.14;
    skylineGroup.add(mesh);

    if (i % 2 === 0) {
      const tierH = 2.6 + (i % 4) * 1.4;
      const crown = new THREE.Mesh(new THREE.BoxGeometry(w * 0.64, tierH, d * 0.64), crownMat);
      crown.position.set(mesh.position.x, baseY + h + tierH * 0.5, mesh.position.z);
      crown.rotation.y = mesh.rotation.y;
      skylineGroup.add(crown);
      if (i % 4 === 0) {
        const spire = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.16, 4.8, 8), crownMat);
        spire.position.set(mesh.position.x, baseY + h + tierH + 2.4, mesh.position.z);
        skylineGroup.add(spire);
        const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.18, 8, 8), warmBeaconMat);
        beacon.position.set(mesh.position.x, baseY + h + tierH + 4.9, mesh.position.z);
        skylineGroup.add(beacon);
      }
    }
  }

  // Far metropolitan horizon silhouette fading into the golden-afternoon haze
  const outerRing = 65;
  for (let i = 0; i < outerRing; i++) {
    const a = (i / outerRing) * Math.PI * 2 + 0.04;
    const dist = 66 + (i % 5) * 9.0;
    const h = 28 + ((i * 17) % 36);
    const w = 5.5 + (i % 4) * 2.4;
    const d = 5.2 + ((i + 2) % 3) * 2.1;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), farTowerMat);
    mesh.position.set(Math.cos(a) * dist, -34 + h * 0.5, Math.sin(a) * dist);
    mesh.rotation.y = -a;
    skylineGroup.add(mesh);
  }
  scene.add(skylineGroup);
  const windowLights=createFacadeTexture(true);
  for(const facade of [midTowerMat,farTowerMat]){
    facade.emissiveMap=windowLights;facade.emissive.setHex(0xffcc9c);facade.emissiveIntensity=.8;
  }
  function blueHour(on){
    const sky=skyDome.material.uniforms;
    sky.uNight.value=on?1:0;
    sky.uHorizon.value.setHex(on?0x995882:0xffc189);
    sky.uMidSky.value.setHex(on?0x23375c:0x908ba9);
    sky.uZenith.value.setHex(on?0x060e29:0x214772);
    sky.uSunGlow.value.setHex(on?0x7398cf:0xffdfa4);
    scene.fog.color.setHex(on?0x414478:0xf3ad8c);
    sun.color.setHex(on?0xa8bdff:0xffe3b3);
    sun.intensity=on?1.43:3.55;
    hemi.intensity=on?.63:.78;
    for(const facade of [midTowerMat,farTowerMat]) facade.emissiveIntensity=on?3:.8;
    terrace.userData.blueHour(on);
  }

  // Subtle architectural concrete rooftop tower structure beneath the playing deck
  const roofUnderSlab = new THREE.Mesh(
    new THREE.BoxGeometry(15.2, 22, 18.8),
    new THREE.MeshStandardMaterial({ color: '#4c545e', roughness: 0.86, metalness: 0.08 }),
  );
  roofUnderSlab.position.set(0, -11.35, 0);
  roofUnderSlab.receiveShadow = true;
  terrace.add(roofUnderSlab);

  const roofCoping = new THREE.Mesh(
    new THREE.BoxGeometry(15.8, 0.42, 19.4),
    new THREE.MeshStandardMaterial({ color: '#787e85', roughness: 0.72, metalness: 0.12 }),
  );
  roofCoping.position.set(0, -0.45, 0);
  roofCoping.receiveShadow = true;
  terrace.add(roofCoping);

  // Active hole container
  let holeGroup = new THREE.Group();
  scene.add(holeGroup);
  // One hole is on the GPU at a time: the previous one is disposed before the next loads.
  let holeModel = null;
  let holeLoad = 0;
  const holeBox = new THREE.Box3();
  const holeSize = new THREE.Vector3();
  const holeMid = new THREE.Vector3();
  let holeMeasured = false;
  const maxAnisotropy = Math.min(caps.maxAnisotropy, renderer.capabilities.getMaxAnisotropy());
  if (typeof window !== 'undefined') {
    window.__gpuBudget = () => ({
      tier: caps.tier,
      pieces: holeModel ? 1 : 0,
      full: holeModel && modelTextureBytes(holeModel) > 0 ? 1 : 0,
      textureBytes: holeModel ? modelTextureBytes(holeModel) : 0,
      textureBudgetBytes: caps.textureBudgetBytes,
      maxTextureDim: caps.maxTextureDim,
    });
  }

  // Golf ball + soft ground contact shadow
  const ballGeo = new THREE.SphereGeometry(BALL_RADIUS, 24, 18);
  const ballMat = new THREE.MeshStandardMaterial({
    color: '#fdfbf7',
    roughness: 0.22,
    metalness: 0.04,
    envMapIntensity: 1.15,
  });
  const ballMesh = new THREE.Mesh(ballGeo, ballMat);
  ballMesh.castShadow = true;
  ballMesh.receiveShadow = true;
  scene.add(ballMesh);

  const contactShadowTex = createContactShadowTexture();
  const ballContactShadow = new THREE.Mesh(
    new THREE.CircleGeometry(BALL_RADIUS * 1.9, 24),
    new THREE.MeshBasicMaterial({
      color: 0xffffff,
      map: contactShadowTex,
      transparent: true,
      opacity: contactShadowTex ? 0.85 : 0.35,
      depthWrite: false,
    }),
  );
  ballContactShadow.rotation.x = -Math.PI / 2;
  ballContactShadow.position.set(0, 0.008, 0);
  scene.add(ballContactShadow);

  // Aiming arrow + trajectory preview line
  const aimGroup = new THREE.Group();
  const aimLineMat = new THREE.LineBasicMaterial({ color: '#f8d578' });
  const aimLineGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
  const aimLine = new THREE.Line(aimLineGeo, aimLineMat);
  aimGroup.add(aimLine);

  const ringGeo = new THREE.RingGeometry(BALL_RADIUS + 0.08, BALL_RADIUS + 0.16, 28);
  ringGeo.rotateX(-Math.PI / 2);
  const ringMat = new THREE.MeshBasicMaterial({ color: '#f8d578', transparent: true, opacity: 0.85 });
  const aimRing = new THREE.Mesh(ringGeo, ringMat);
  aimGroup.add(aimRing);
  aimGroup.visible = false;
  scene.add(aimGroup);

  // State
  let currentHole = null;
  let ball = { x: 0, z: 0, vx: 0, vz: 0, moving: false, sunk: false };
  let lastRestPos = [0, 0];
  let cameraMode = 'follow'; // 'follow' | 'overhead' | 'orbit'
  let orbitAngle = 0.0;
  let orbitPitch = 0.58;
  let orbitDist = 15.5;
  let isAiming = false;
  let isOrbiting = false;
  let aimStart = { x: 0, y: 0 };
  let aimAngle = -Math.PI / 2;
  let aimPower = 0;
  let demoQueue = [];
  let demoTimer = null;
  let accumulator = 0;
  let lastTime = performance.now();
  let bounceCooldown = 0;

  const raycaster = new THREE.Raycaster();
  const groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);

  function pointerToGround(clientX, clientY) {
    const rect = renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    );
    raycaster.setFromCamera(ndc, camera);
    const out = new THREE.Vector3();
    return raycaster.ray.intersectPlane(groundPlane, out) ? out : null;
  }

  function clearDemo() {
    demoQueue = [];
    if (demoTimer !== null) {
      clearTimeout(demoTimer);
      demoTimer = null;
    }
  }

  function placeBall(x, z) {
    ball = { x, z, vx: 0, vz: 0, moving: false, sunk: false };
    lastRestPos = [x, z];
    ballMesh.position.set(x, BALL_RADIUS, z);
    ballMesh.scale.set(1, 1, 1);
    ballMesh.visible = true;
    ballContactShadow.position.set(x, 0.008, z);
    ballContactShadow.visible = true;
  }

  function updateAimVisual() {
    if (!currentHole || !isAiming || aimPower < MIN_PUTT_POWER) {
      aimGroup.visible = false;
      onPower?.(0);
      return;
    }
    aimGroup.visible = true;
    aimRing.position.set(ball.x, 0.025, ball.z);

    // Short predictive bounce preview (first ~1.2s of roll)
    const preview = simulateShot([ball.x, ball.z], aimAngle, aimPower, currentHole, { recordTrail: true });
    const pts = (preview.trail || [[ball.x, ball.z]]).slice(0, 18).map(([px, pz]) => new THREE.Vector3(px, 0.04, pz));
    aimLine.geometry.dispose();
    aimLine.geometry = new THREE.BufferGeometry().setFromPoints(pts);
    onPower?.(Math.min(1, aimPower / MAX_PUTT_POWER));
  }

  function launchPutt(angle, power, { isDemo = false } = {}) {
    if (!currentHole || ball.moving || ball.sunk) return;
    lastRestPos = [ball.x, ball.z];
    ball.vx = Math.cos(angle) * power;
    ball.vz = Math.sin(angle) * power;
    ball.moving = true;
    aimGroup.visible = false;
    onPower?.(0);
    audio?.playPutt(power / MAX_PUTT_POWER);
    onStroke?.({ isDemo });
  }

  // Pointer controls: left-drag aims & putts; right-drag (or Shift-drag) orbits camera
  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (!currentHole) return;
    renderer.domElement.setPointerCapture(e.pointerId);
    if (e.button === 2 || e.shiftKey || cameraMode === 'orbit') {
      isOrbiting = true;
      aimStart = { x: e.clientX, y: e.clientY };
      return;
    }
    if (ball.moving || ball.sunk) return;
    demoQueue = [];
    isAiming = true;
    aimStart = { x: e.clientX, y: e.clientY };
    aimPower = 0;
  });

  renderer.domElement.addEventListener('pointermove', (e) => {
    if (isOrbiting) {
      const dx = e.clientX - aimStart.x;
      const dy = e.clientY - aimStart.y;
      aimStart = { x: e.clientX, y: e.clientY };
      orbitAngle -= dx * 0.007;
      orbitPitch = Math.max(0.24, Math.min(1.42, orbitPitch + dy * 0.006));
      return;
    }
    if (!isAiming || !currentHole) return;
    const hit = pointerToGround(e.clientX, e.clientY);
    if (!hit) return;
    // Pull back from the ball like a slingshot/putter: aiming direction is ball -> opposite of drag point
    const dx = ball.x - hit.x;
    const dz = ball.z - hit.z;
    const dist = Math.hypot(dx, dz);
    if (dist > 0.15) {
      aimAngle = Math.atan2(dz, dx);
      aimPower = Math.min(MAX_PUTT_POWER, dist * 2.4);
      updateAimVisual();
    } else {
      aimPower = 0;
      updateAimVisual();
    }
  });

  function endPointer() {
    if (isOrbiting) {
      isOrbiting = false;
      return;
    }
    if (!isAiming) return;
    isAiming = false;
    if (aimPower >= MIN_PUTT_POWER) {
      launchPutt(aimAngle, aimPower);
    } else {
      aimGroup.visible = false;
      onPower?.(0);
    }
  }

  renderer.domElement.addEventListener('pointerup', endPointer);
  renderer.domElement.addEventListener('pointercancel', endPointer);
  renderer.domElement.addEventListener('contextmenu', (e) => e.preventDefault());
  renderer.domElement.addEventListener('wheel', (e) => {
    e.preventDefault();
    orbitDist = Math.max(7.5, Math.min(28, orbitDist + e.deltaY * 0.01));
  }, { passive: false });

  async function loadHole(item) {
    clearDemo();
    isAiming = false;
    aimGroup.visible = false;
    onPower?.(0);

    // Free the previous hole (geometry, materials and textures) before the next one loads
    const load = ++holeLoad;
    scene.remove(holeGroup);
    if (holeModel) disposeModel(holeModel);
    holeModel = null;
    holeMeasured = false;
    holeGroup = new THREE.Group();
    scene.add(holeGroup);

    currentHole = item.hole;
    placeBall(currentHole.tee[0], currentHole.tee[1]);
    orbitAngle = Math.atan2(currentHole.tee[0] - currentHole.cup[0], currentHole.tee[1] - currentHole.cup[1]);

    // merged to one mesh per material: a hole is static, and this cuts its draw calls
    let loaded;
    try {
      loaded = await loadPartModel(item.hole.gltfUrl, { merge: true });
    } catch (err) {
      if (load !== holeLoad) return;
      console.error(`Failed to load ${item.id}:`, err);
      // the hole fails alone: a plain green stands in and the walls still play
      loaded = createHolePlaceholder(item.hole);
      holeModel = loaded;
      holeGroup.add(loaded);
      terrace.userData.fitBounds(holeBox.setFromObject(loaded));
      onStatus?.('This hole\'s model could not be loaded; playing it on a plain green.');
      return;
    }
    if (load !== holeLoad) {
      // another hole was picked while this one was downloading
      disposeModel(loaded);
      return;
    }
    loaded.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    holeModel = loaded;
    holeGroup.add(loaded);
    holeBox.setFromObject(loaded);
    if (!holeBox.isEmpty()) {
      terrace.userData.fitBounds(holeBox);
      holeBox.getSize(holeSize);
      holeBox.getCenter(holeMid);
      holeMeasured = true;
    }
    applyModelTextures(loaded, { maxDim: caps.maxTextureDim, anisotropy: maxAnisotropy })
      .catch((err) => console.warn('Hole textures unavailable:', err?.message ?? err));
    onStatus?.('Drag backward from the ball to aim and release to putt.');
  }

  function resetBall() {
    if (!currentHole) return;
    clearDemo();
    placeBall(currentHole.tee[0], currentHole.tee[1]);
    onStatus?.('Ball reset to tee. Drag to aim your putt.');
  }

  function playWitnessDemo() {
    if (!currentHole || !currentHole.solution?.length) return;
    clearDemo();
    placeBall(currentHole.tee[0], currentHole.tee[1]);
    demoQueue = currentHole.solution.map((s) => ({ ...s }));
    const first = demoQueue.shift();
    onStatus?.('Playing verified witness shot.');
    launchPutt(first.angle, first.power, { isDemo: true });
  }

  function cycleCameraMode() {
    cameraMode = cameraMode === 'follow' ? 'overhead' : cameraMode === 'overhead' ? 'orbit' : 'follow';
    return cameraMode;
  }

  function resize() {
    const w = Math.max(1, host.clientWidth);
    const h = Math.max(1, host.clientHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }
  window.addEventListener('resize', resize);

  function animate(now) {
    requestAnimationFrame(animate);
    const frameDt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;
    if (bounceCooldown > 0) bounceCooldown -= frameDt;

    if (currentHole && ball.moving) {
      accumulator += frameDt;
      while (accumulator >= FIXED_DT && ball.moving) {
        accumulator -= FIXED_DT;
        const next = stepBall(ball, currentHole, FIXED_DT);
        if (next.bounced && bounceCooldown <= 0) {
          audio?.playBounce(next.bounceSpeed);
          bounceCooldown = 0.055;
        }
        ball = next;
        if (next.outOfBounds) {
          placeBall(lastRestPos[0], lastRestPos[1]);
          onStatus?.('Ball rolled off the rooftop. Returned to previous lie.');
          break;
        }
        if (next.sunk) {
          ballMesh.position.set(currentHole.cup[0], BALL_RADIUS * 0.25, currentHole.cup[1]);
          ballMesh.scale.set(0.75, 0.75, 0.75);
          ballContactShadow.visible = false;
          audio?.playCupSink();
          demoQueue = [];
          onSink?.();
          break;
        }
      }
      if (!ball.sunk) {
        ballMesh.position.set(ball.x, BALL_RADIUS, ball.z);
        ballContactShadow.position.set(ball.x, 0.008, ball.z);
      }
      if (!ball.moving && !ball.sunk && demoQueue.length > 0 && demoTimer === null) {
        const nextShot = demoQueue.shift();
        demoTimer = setTimeout(() => {
          demoTimer = null;
          launchPutt(nextShot.angle, nextShot.power, { isDemo: true });
        }, 420);
      }
    }

    // Smooth camera tracking
    if (currentHole) {
      const target = new THREE.Vector3();
      const desiredPos = new THREE.Vector3();
      if (cameraMode === 'overhead') {
        const mx = (currentHole.tee[0] + currentHole.cup[0]) * 0.5;
        const mz = (currentHole.tee[1] + currentHole.cup[1]) * 0.5;
        if (holeMeasured) {
          // frame the whole course, whatever the canvas shape
          const y = overheadHeight(holeSize.x, holeSize.z + 3.2, camera.aspect, camera.fov);
          target.set(holeMid.x, 0, holeMid.z);
          desiredPos.set(holeMid.x, y, holeMid.z + y * 0.15);
        } else {
          target.set(mx, 0, mz);
          desiredPos.set(mx, 21.5, mz + 3.2);
        }
      } else if (cameraMode === 'orbit') {
        const mx = (currentHole.tee[0] + currentHole.cup[0]) * 0.5;
        const mz = (currentHole.tee[1] + currentHole.cup[1]) * 0.5;
        target.set(mx, 0.5, mz);
        desiredPos.set(
          mx + Math.sin(orbitAngle) * Math.cos(orbitPitch) * orbitDist,
          Math.sin(orbitPitch) * orbitDist + 1.5,
          mz + Math.cos(orbitAngle) * Math.cos(orbitPitch) * orbitDist,
        );
      } else {
        // Follow mode: sits behind ball looking toward cup
        const toCupX = currentHole.cup[0] - ball.x;
        const toCupZ = currentHole.cup[1] - ball.z;
        const len = Math.max(0.5, Math.hypot(toCupX, toCupZ));
        const dirX = toCupX / len;
        const dirZ = toCupZ / len;
        target.set(ball.x + dirX * 3.3, .96, ball.z + dirZ * 3.3);
        desiredPos.set(ball.x - dirX * 7.65, 4.68, ball.z - dirZ * 7.65);
      }
      camera.position.lerp(desiredPos, 0.08);
      camera.lookAt(target);
    }

    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);

  return {
    loadHole,
    resetBall,
    playWitnessDemo,
    cycleCameraMode,
    blueHour,
    setOrbitPreset(angle, pitch, dist) {
      cameraMode = 'orbit';
      orbitAngle = angle;
      orbitPitch = pitch;
      orbitDist = dist;
    },
  };
}
