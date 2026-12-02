// Project-owned local and registry check adapter for skyline-golf.
import { join } from 'node:path';
import { readBaseJson } from './lib/common.mjs';
import { loadExistingHolesContext, verifyHoleBundle } from './golf-hole.mjs';

export async function runTemplateCheck(submission) {
  const item = readBaseJson(join(submission.root, 'desk/items', `${submission.itemId}.json`), { unsignedIntegers: false });
  const { fingerprints } = loadExistingHolesContext(join(submission.root, 'parts'), submission.itemId);
  return verifyHoleBundle({
    itemId: submission.itemId,
    files: submission.files,
    spec: item.spec,
    existingFingerprints: fingerprints,
    bundleSha256: submission.bundleSha256 ?? '',
  });
}
