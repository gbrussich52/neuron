// Claude Opus 5.6, 2026-12-22: the owner's name was written into three files, so notes by anyone else who installed Neuron
// never counted as their own. It now comes from NEURON_OWNER or the vault's .neuron/center.json.
import { readFileSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';

export function ownerName(kbDir = process.env.KB_DIR || join(homedir(), 'knowledge-base')) {
  if (process.env.NEURON_OWNER) return process.env.NEURON_OWNER;
  try {
    return JSON.parse(readFileSync(join(kbDir, '.neuron', 'center.json'), 'utf8')).owner || 'Owner';
  } catch {
    return 'Owner';
  }
}

export const ownerId = kbDir => ownerName(kbDir).toLowerCase();
