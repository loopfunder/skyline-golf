// Interactive Three.js 3D viewport + drag-to-aim putting controller for Skyline Rooftop Mini-Golf.
import * as THREE from '../vendor/three.mjs';
import { loadPartModel } from './gltf-loader.js';
import {
  BALL_RADIUS,
  FIXED_DT,
  MAX_PUTT_POWER,
  MIN_PUTT_POWER,
  simulateShot,
  stepBall,
} from './golf-physics.mjs';

export function createGolfGame3D({ host, audio, onStroke, onSink, onStatus, onPower }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#19283b');
  scene.fog = new THREE.Fog('#19283b', 28, 86);

  const camera = new THREE.PerspectiveCamera(46, Math.max(1, host.clientWidth) / Math.max(1, host.clientHeight), 0.1, 180);
  camera.position.set(0, 10.5, 14.5);

  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(Math.max(1, host.clientWidth), Math.max(1, host.clientHeight));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  host.appendChild(renderer.domElement);

  // Golden-hour rooftop lighting
  const hemi = new THREE.HemisphereLight('#ffdca8', '#253954', 0.85);
  scene.add(hemi);

  const sun = new THREE.DirectionalLight('#fff0d2', 1.65);
  sun.position.set(14, 24, 11);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.camera.near = 2;
  sun.shadow.camera.far = 65;
  sun.shadow.camera.left = -16;
  sun.shadow.camera.right = 16;
  sun.shadow.camera.top = 16;
  sun.shadow.camera.bottom = -16;
  scene.add(sun);

  const rimLight = new THREE.DirectionalLight('#7bb3e8', 0.55);
  rimLight.position.set(-16, 10, -14);
  scene.add(rimLight);

  // Surrounding distant twilight skyline silhouettes so the rooftop feels suspended above a city
  const skylineGroup = new THREE.Group();
  const towerMat = new THREE.MeshStandardMaterial({ color: '#132030', roughness: 0.9, metalness: 0.1 });
  const winMat = new THREE.MeshBasicMaterial({ color: '#f5cb7a' });
  const ring = 26;
  for (let i = 0; i < ring; i++) {
    const a = (i / ring) * Math.PI * 2;
    const dist = 26 + (i % 4) * 5.5;
    const h = 10 + ((i * 7) % 18);
    const w = 3.2 + (i % 3) * 1.4;
    const d = 3.2 + ((i + 1) % 3) * 1.2;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), towerMat);
    mesh.position.set(Math.cos(a) * dist, h * 0.5 - 16, Math.sin(a) * dist);
    skylineGroup.add(mesh);
    if (i % 2 === 0) {
      const beacon = new THREE.Mesh(new THREE.BoxGeometry(w * 0.5, 0.25, d * 0.5), winMat);
      beacon.position.set(mesh.position.x, mesh.position.y + h * 0.5 + 0.15, mesh.position.z);
      skylineGroup.add(beacon);
    }
  }
  scene.add(skylineGroup);

  // Active hole container
  let holeGroup = new THREE.Group();
  scene.add(holeGroup);

  // Golf ball
  const ballGeo = new THREE.SphereGeometry(BALL_RADIUS, 20, 16);
  const ballMat = new THREE.MeshStandardMaterial({ color: '#fcfaf5', roughness: 0.26, metalness: 0.05 });
  const ballMesh = new THREE.Mesh(ballGeo, ballMat);
  ballMesh.castShadow = true;
  ballMesh.receiveShadow = true;
  scene.add(ballMesh);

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

    // Clear previous hole mesh
    scene.remove(holeGroup);
    holeGroup.traverse((obj) => {
      if (obj.isMesh) {
        obj.geometry?.dispose();
        if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
        else obj.material?.dispose();
      }
    });
    holeGroup = new THREE.Group();
    scene.add(holeGroup);

    currentHole = item.hole;
    placeBall(currentHole.tee[0], currentHole.tee[1]);
    orbitAngle = Math.atan2(currentHole.tee[0] - currentHole.cup[0], currentHole.tee[1] - currentHole.cup[1]);

    const loaded = await loadPartModel(currentHole.gltfUrl);
    loaded.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    holeGroup.add(loaded);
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
          audio?.playCupSink();
          demoQueue = [];
          onSink?.();
          break;
        }
      }
      if (!ball.sunk) {
        ballMesh.position.set(ball.x, BALL_RADIUS, ball.z);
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
        target.set(mx, 0, mz);
        desiredPos.set(mx, 21.5, mz + 3.2);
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
        target.set(ball.x + dirX * 2.5, 0.3, ball.z + dirZ * 2.5);
        desiredPos.set(ball.x - dirX * 7.8, 6.2, ball.z - dirZ * 7.8);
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
    setOrbitPreset(angle, pitch, dist) {
      cameraMode = 'orbit';
      orbitAngle = angle;
      orbitPitch = pitch;
      orbitDist = dist;
    },
  };
}
