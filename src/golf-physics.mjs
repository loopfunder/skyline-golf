// Shared deterministic 2D/3D rooftop mini-golf physics engine.
// Used identically by the sandbox solvability checker (Node) and the live Three.js game (browser).

export const BALL_RADIUS = 0.11;
export const CUP_RADIUS = 0.24;
export const CUP_CAPTURE_SPEED = 4.4;
export const MAX_PUTT_POWER = 14.0;
export const MIN_PUTT_POWER = 0.4;
export const WALL_RESTITUTION = 0.78;
export const BUMPER_RESTITUTION = 0.88;
export const ROLLING_FRICTION = 1.65; // m/s^2 linear deceleration
export const AIR_DRAG = 0.12; // 1/s proportional damping
export const STOP_SPEED = 0.045;
export const FIXED_DT = 1 / 120;
export const MAX_SHOT_SECONDS = 12.0;

export const PLAY_BOUNDS = Object.freeze({
  minX: -8.0,
  maxX: 8.0,
  minZ: -12.0,
  maxZ: 12.0,
});

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

export function dist2D(ax, az, bx, bz) {
  return Math.hypot(ax - bx, az - bz);
}

export function pointToSegment(px, pz, x1, z1, x2, z2) {
  const dx = x2 - x1;
  const dz = z2 - z1;
  const lenSq = dx * dx + dz * dz;
  if (lenSq <= 1e-12) {
    const ox = px - x1;
    const oz = pz - z1;
    const d = Math.hypot(ox, oz);
    return { dist: d, cx: x1, cz: z1, nx: d > 1e-9 ? ox / d : 0, nz: d > 1e-9 ? oz / d : 1 };
  }
  const t = clamp(((px - x1) * dx + (pz - z1) * dz) / lenSq, 0, 1);
  const cx = x1 + t * dx;
  const cz = z1 + t * dz;
  const ox = px - cx;
  const oz = pz - cz;
  const d = Math.hypot(ox, oz);
  if (d > 1e-9) {
    return { dist: d, cx, cz, nx: ox / d, nz: oz / d };
  }
  const len = Math.sqrt(lenSq);
  return { dist: 0, cx, cz, nx: -dz / len, nz: dx / len };
}

export function stepBall(state, hole, dt = FIXED_DT) {
  let { x, z, vx, vz } = state;
  let bounced = false;
  let bounceSpeed = 0;

  const initSpeed = Math.hypot(vx, vz);
  if (initSpeed <= STOP_SPEED) {
    return { x, z, vx: 0, vz: 0, moving: false, sunk: false, outOfBounds: false, bounced: false, bounceSpeed: 0 };
  }

  // Substep integration so single-substep travel stays strictly below 0.4 * BALL_RADIUS (prevents high-speed wall tunneling).
  const substeps = Math.max(1, Math.ceil((initSpeed * dt) / (BALL_RADIUS * 0.4)));
  const subDt = dt / substeps;
  const walls = hole.walls || [];
  const bumpers = hole.bumpers || [];
  const bounds = hole.bounds || PLAY_BOUNDS;
  const [cupX, cupZ] = hole.cup;

  for (let sub = 0; sub < substeps; sub++) {
    const speed = Math.hypot(vx, vz);
    if (speed <= STOP_SPEED) {
      return { x, z, vx: 0, vz: 0, moving: false, sunk: false, outOfBounds: false, bounced, bounceSpeed };
    }

    const nextSpeed = Math.max(0, speed - (ROLLING_FRICTION + AIR_DRAG * speed) * subDt);
    const scale = nextSpeed / speed;
    vx *= scale;
    vz *= scale;

    x += vx * subDt;
    z += vz * subDt;

    for (let pass = 0; pass < 2; pass++) {
      for (let i = 0; i < walls.length; i++) {
        const [x1, z1, x2, z2] = walls[i];
        const hit = pointToSegment(x, z, x1, z1, x2, z2);
        if (hit.dist < BALL_RADIUS) {
          const pen = BALL_RADIUS - hit.dist;
          x += hit.nx * pen;
          z += hit.nz * pen;
          const vn = vx * hit.nx + vz * hit.nz;
          if (vn < 0) {
            vx -= (1 + WALL_RESTITUTION) * vn * hit.nx;
            vz -= (1 + WALL_RESTITUTION) * vn * hit.nz;
            bounced = true;
            bounceSpeed = Math.max(bounceSpeed, -vn);
          }
        }
      }

      for (let i = 0; i < bumpers.length; i++) {
        const [bx, bz, br] = bumpers[i];
        const ox = x - bx;
        const oz = z - bz;
        const d = Math.hypot(ox, oz);
        const minDist = br + BALL_RADIUS;
        if (d < minDist) {
          const nx = d > 1e-9 ? ox / d : 1;
          const nz = d > 1e-9 ? oz / d : 0;
          x = bx + nx * minDist;
          z = bz + nz * minDist;
          const vn = vx * nx + vz * nz;
          if (vn < 0) {
            vx -= (1 + BUMPER_RESTITUTION) * vn * nx;
            vz -= (1 + BUMPER_RESTITUTION) * vn * nz;
            bounced = true;
            bounceSpeed = Math.max(bounceSpeed, -vn);
          }
        }
      }
    }

    if (x < bounds.minX - 0.5 || x > bounds.maxX + 0.5 || z < bounds.minZ - 0.5 || z > bounds.maxZ + 0.5) {
      return { x, z, vx: 0, vz: 0, moving: false, sunk: false, outOfBounds: true, bounced, bounceSpeed };
    }

    const dc = Math.hypot(x - cupX, z - cupZ);
    const curSpeed = Math.hypot(vx, vz);
    if (dc < CUP_RADIUS) {
      if (curSpeed <= CUP_CAPTURE_SPEED) {
        return { x: cupX, z: cupZ, vx: 0, vz: 0, moving: false, sunk: true, outOfBounds: false, bounced, bounceSpeed };
      }
      const pull = 1.8 * subDt;
      vx += ((cupX - x) / Math.max(dc, 0.05)) * pull;
      vz += ((cupZ - z) / Math.max(dc, 0.05)) * pull;
    }
  }

  const finalSpeed = Math.hypot(vx, vz);
  if (finalSpeed <= STOP_SPEED) {
    return { x, z, vx: 0, vz: 0, moving: false, sunk: false, outOfBounds: false, bounced, bounceSpeed };
  }
  return { x, z, vx, vz, moving: true, sunk: false, outOfBounds: false, bounced, bounceSpeed };
}

export function simulateShot(startPos, angle, power, hole, { recordTrail = false } = {}) {
  let state = {
    x: startPos[0],
    z: startPos[1],
    vx: Math.cos(angle) * power,
    vz: Math.sin(angle) * power,
  };
  const maxSteps = Math.round(MAX_SHOT_SECONDS / FIXED_DT);
  let bounces = 0;
  let steps = 0;
  const trail = recordTrail ? [[state.x, state.z]] : null;

  for (let s = 0; s < maxSteps; s++) {
    steps++;
    const next = stepBall(state, hole, FIXED_DT);
    if (next.bounced) bounces++;
    if (recordTrail && (s % 4 === 0 || !next.moving)) {
      trail.push([Number(next.x.toFixed(3)), Number(next.z.toFixed(3))]);
    }
    state = next;
    if (next.sunk) {
      return { sunk: true, outOfBounds: false, finalPos: [next.x, next.z], steps, bounces, trail };
    }
    if (next.outOfBounds) {
      return { sunk: false, outOfBounds: true, finalPos: [next.x, next.z], steps, bounces, trail };
    }
    if (!next.moving) {
      return { sunk: false, outOfBounds: false, finalPos: [next.x, next.z], steps, bounces, trail };
    }
  }
  return { sunk: false, outOfBounds: false, timedOut: true, finalPos: [state.x, state.z], steps, bounces, trail };
}

export function verifySolution(hole) {
  let pos = [hole.tee[0], hole.tee[1]];
  let totalBounces = 0;
  for (let i = 0; i < hole.solution.length; i++) {
    const shot = hole.solution[i];
    const res = simulateShot(pos, shot.angle, shot.power, hole);
    totalBounces += res.bounces;
    if (res.outOfBounds) {
      return { ok: false, reason: `solution shot ${i + 1} rolled out of bounds at (${res.finalPos[0].toFixed(2)}, ${res.finalPos[1].toFixed(2)})` };
    }
    if (res.timedOut) {
      return { ok: false, reason: `solution shot ${i + 1} did not settle within ${MAX_SHOT_SECONDS}s` };
    }
    if (res.sunk) {
      return { ok: true, strokes: i + 1, bounces: totalBounces };
    }
    pos = res.finalPos;
  }
  const distToCup = dist2D(pos[0], pos[1], hole.cup[0], hole.cup[1]);
  return {
    ok: false,
    reason: `solution did not sink the ball within ${hole.solution.length} shot(s) (ended ${distToCup.toFixed(2)} m from cup)`,
  };
}
