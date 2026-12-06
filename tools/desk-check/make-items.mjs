// Generates desk/items/h001.json through desk/items/h018.json for Skyline Rooftop Mini-Golf.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { TIER_TRIANGLE_RANGES } from './golf-hole.mjs';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const ITEMS_DIR = join(ROOT, 'desk/items');

export const HOLES = [
  // Founding 3 seeds (built in Blender 5.3)
  { id: 'h001', title: 'Terrace Straightaway', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'Clean timber-trimmed opening straightaway with a single copper center post and rooftop parapet planters.', seed: true },
  { id: 'h002', title: 'Brick Arch Dogleg', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 2, theme: 'Right-hand rooftop dogleg framed by a terracotta brick archway and chamfered bank wall.', seed: true },
  { id: 'h003', title: 'Twin Pillar Bank Shot', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 3, theme: 'Sunlit split fairway guarded by twin octagonal limestone bollards and angled bounce rails.', seed: true },

  // Open starter holes (h004..h008)
  { id: 'h004', title: 'Skylight Chevron Run', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'Angled chevron wall guiding bank shots past a recessed skylight frame toward a corner cup.' },
  { id: 'h005', title: 'Cedar Pergola Alley', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'Slatted cedar pergola beams overhead with two staggered timber baffles down a long narrow lane.' },
  { id: 'h006', title: 'Copper Lantern Bend', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'Soft L-shaped rooftop terrace lit by corner brass lanterns and a single central rebound bollard.' },
  { id: 'h007', title: 'Chimney Stack Chicane', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'S-bend fairway weaving cleanly between two warm brick rooftop chimney stacks.' },
  { id: 'h008', title: 'Greenhouse Glass Gate', tier: 'starter', effort: 'light', parRange: [2, 3], minObs: 1, theme: 'Steel-framed conservatory arch opening onto a diamond putting green.' },

  // Open standard holes (h009..h014)
  { id: 'h009', title: 'Water Tower Split', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 2, theme: 'Dual-lane fairway splitting around timber water-tower stilts before converging on the cup.' },
  { id: 'h010', title: 'Pinball Courtyard', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 3, theme: 'Wide stone courtyard studded with five staggered brass rebound bumpers.' },
  { id: 'h011', title: 'Terracotta Switchback', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 2, theme: 'Double-hairpin switchback demanding two crisp bank shots off angled terracotta walls.' },
  { id: 'h012', title: 'Penthouse Balcony Ricochet', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 2, theme: 'Asymmetric balcony deck with a 45-degree marble backboard for one-bounce eagle lines.' },
  { id: 'h013', title: 'Clocktower Gatehouse', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 2, theme: 'Tall stone clock archway framing a tight center slot with protective flanking bumpers.' },
  { id: 'h014', title: 'Solarium Diamond', tier: 'standard', effort: 'standard', parRange: [3, 4], minObs: 3, theme: 'Octagonal atrium green with four angled corner reflectors and a central planter island.' },

  // Open showcase holes (h015..h018)
  { id: 'h015', title: 'Skybridge Crossing', tier: 'showcase', effort: 'heavy', parRange: [3, 5], minObs: 3, theme: 'Elevated steel truss skybridge linking two rooftop decks with tight guardrail corridors.' },
  { id: 'h016', title: 'Observatory Dome Spiral', tier: 'showcase', effort: 'heavy', parRange: [3, 5], minObs: 4, theme: 'Curved brass-ribbed observatory pavilion wrapping a sweeping circular approach to the cup.' },
  { id: 'h017', title: 'Grand Pavilion Labyrinth', tier: 'showcase', effort: 'heavy', parRange: [4, 5], minObs: 4, theme: 'Multi-chamber architectural pavilion offering both a safe par route and a risky bank-shot shortcut.' },
  { id: 'h018', title: 'Skyline Finale Crown', tier: 'showcase', effort: 'heavy', parRange: [4, 5], minObs: 4, theme: 'Eighteenth-hole rooftop amphitheater with tiered perimeter walls, twin colonnades, and a champion green.' },
];

const TIER_POINTS = { starter: 20, standard: 40, showcase: 70 };

const TIER_EFFORT = {
  starter: { minutes: 20, model: 'light', why: 'Single fairway layout with one or two obstacles and a verified witness putt.' },
  standard: { minutes: 35, model: 'standard', why: 'Multi-obstacle architectural rooftop hole with angled bank walls or twin lanes.' },
  showcase: { minutes: 60, model: 'heavy', why: 'Landmark rooftop pavilion hole with layered architecture and multi-route play.' },
};

export function buildItemDoc(h, index) {
  const tri = TIER_TRIANGLE_RANGES[h.tier];
  const holeNum = index + 1;
  const title = `Hole ${holeNum} — ${h.title}`;
  const reserved = Boolean(h.seed);
  const briefParts = [];
  if (reserved) {
    briefParts.push(
      `Reserved founding seed slot (${h.id} is listed in desk/kit.json seedIds and is not open to claim on the public desk).`,
    );
  }
  briefParts.push(
    `Build Hole ${holeNum} (${h.title}) for Skyline Rooftop Mini-Golf as a self-contained Rung 1 bundle under parts/${h.id}/ containing up to 3 UTF-8 files: build.py, hole.gltf, and hole.json (at most 2 MiB total).`,
    `Architectural theme: ${h.theme}`,
    `Coordinates: Y = 0.0 m is the green fairway surface. Playable hole.json deck bounds (tee, cup, walls, bumpers): X in [-8.0, 8.0] m, Z in [-12.0, 12.0] m. Outer hole.gltf 3D mesh envelope (including rims and architecture): X in [-8.8, 8.8] m, Z in [-12.8, 12.8] m, Y in [-1.6, 7.5] m.`,
    `In hole.json declare par (${h.parRange[0]}..${h.parRange[1]}), tee [x, z], cup [x, z] (at least 4.0 m apart), walls [[x1, z1, x2, z2], ...] (4..48 segments enclosing the fairway plus obstacles), bumpers [[x, z, r], ...], and a witness solution array of 1..par shots [{ angle, power }] that rolls cleanly into the cup under src/golf-physics.mjs.`,
    `In Blender, run tools/blender/export_hole.py or export an embedded glTF 2.0 JSON (zero external URIs, ${tri.min}..${tri.max} triangles, 2..24 PBR materials, at most 8 embedded images/textures in PNG or JPEG up to 1024 px per side, with UVs exported). Verify locally with: node tools/desk-check/local.mjs parts/${h.id}.`,
  );
  const brief = briefParts.join('\n\n');

  const acceptance = [
    `Up to 3 UTF-8 files under parts/${h.id}/: build.py, hole.gltf, and hole.json (hole.gltf and hole.json required, total <= 2 MiB, clean UTF-8, zero external URIs).`,
    `hole.json passes strict schema validation (playable deck X in [-8.0, 8.0] m, Z in [-12.0, 12.0] m, par ${h.parRange[0]}..${h.parRange[1]}, at least ${h.minObs} internal walls or bumpers, clear tee and cup zones).`,
    `Deterministic physics check verifies that solution sinks the ball from tee to cup within par without leaving bounds.`,
    `hole.gltf stays inside the rooftop mesh envelope (X in [-8.8, 8.8] m, Z in [-12.8, 12.8] m, Y in [-1.6, 7.5] m), covers tee and cup, uses ${tri.min}..${tri.max} triangles, 2..24 PBR materials, at most 8 embedded images/textures (PNG/JPEG, <= 1024 px), and differs cleanly from existing holes.`,
  ].join('\n');

  return {
    item_id: h.id,
    title,
    reserved,
    status: reserved ? 'reserved_seed' : 'open',
    brief,
    acceptance,
    slot_path: `parts/${h.id}`,
    slot_kind: 'bundle',
    check_kind: 'auto',
    points: TIER_POINTS[h.tier],
    depends_on: [],
    detail: {
      summary: `${reserved ? 'Reserved founding seed slot (not open on the desk). ' : ''}${h.theme} Par ${h.parRange[0]} to ${h.parRange[1]}, ${tri.min} to ${tri.max} triangles.`,
      tier: h.tier,
      effort: TIER_EFFORT[h.tier],
      preview: h.seed ? `thumbs/${h.id}.svg` : `thumbs/slot-${h.id}.svg`,
      needs: ['Blender 4.0+', 'Embedded glTF 2.0 (<= 8 images/textures)', 'Verified witness putt'],
    },
    spec: {
      hole_number: holeNum,
      tier: h.tier,
      par_range: h.parRange,
      min_internal_walls_or_bumpers: h.minObs,
      triangle_range: tri,
      limits: {
        max_files: 3,
        max_bytes: 2 * 1024 * 1024,
        max_textures: 8,
        max_texture_dim: 1024,
      },
    },
  };
}

export function generateAllItems(root = ROOT) {
  const dir = join(root, 'desk/items');
  mkdirSync(dir, { recursive: true });
  for (let i = 0; i < HOLES.length; i++) {
    const doc = buildItemDoc(HOLES[i], i);
    writeFileSync(join(dir, `${doc.item_id}.json`), `${JSON.stringify(doc, null, 2)}\n`, 'utf8');
  }
  console.log(`ITEMS OK: wrote ${HOLES.length} hole tickets to desk/items/`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  generateAllItems();
}
