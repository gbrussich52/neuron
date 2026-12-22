import { it, expect, beforeEach, afterEach } from 'vitest';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join } from 'path';
import { ownerName, ownerId } from '../lib/owner.js';
import { validateFile } from '../validate.js';

// Claude Opus 5.6, 2026-12-22: a note is trusted at birth only when its author is the person who owns this vault.
let kb, old;
beforeEach(() => {
  kb = mkdtempSync(join(tmpdir(), 'kb-'));
  old = { ...process.env };
  delete process.env.NEURON_OWNER;
  process.env.KB_DIR = kb;
});
afterEach(() => { process.env = old; rmSync(kb, { recursive: true, force: true }); });

it('reads the owner from the vault, and trusts nobody by name without it', () => {
  expect(ownerName()).toBe('Owner');
  expect(validateFile('# A\nbody', { author: 'giani' }).content).toContain('trust: unverified');
  mkdirSync(join(kb, '.neuron'));
  writeFileSync(join(kb, '.neuron', 'center.json'), '{"owner": "Sam"}');
  expect(ownerId()).toBe('sam');
  expect(validateFile('# A\nbody', { author: 'sam' }).content).toContain('trust: verified');
  expect(validateFile('# A\nbody', { author: 'giani' }).content).toContain('trust: unverified');
});
