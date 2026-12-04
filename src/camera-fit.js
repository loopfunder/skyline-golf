// Camera framing helpers. Pure: sizes in, a distance out.

// Height above the ground at which a camera looking straight down sees a width x depth area
// in full. The fixed height used before cut the course off on wide, short canvases.
export function overheadHeight(width, depth, aspect, fovDeg = 46, { margin = 1.12, min = 12, max = 60 } = {}) {
  const a = Number.isFinite(aspect) && aspect > 0 ? aspect : 16 / 9;
  const tanV = Math.tan((fovDeg * Math.PI) / 360);
  const w = Math.max(0, Number(width) || 0);
  const d = Math.max(0, Number(depth) || 0);
  const need = Math.max(d / (2 * tanV), w / (2 * tanV * a)) * margin;
  return Math.min(max, Math.max(min, need));
}
