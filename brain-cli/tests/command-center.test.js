import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { mkdirSync, mkdtempSync, rmSync, readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join } from 'path';
import { writeProjectNode } from '../projects.js';
import { buildCommandCenter } from '../command-center.js';

let kb;
beforeEach(() => { kb = mkdtempSync(join(tmpdir(), 'kb-')); });
afterEach(() => { rmSync(kb, { recursive: true, force: true }); });

it('builds a table linking each project, newest first, when no note has a kind yet', () => {
  writeProjectNode(kb, { slug: 'pap', title: 'Property Appraiser Pro', status: 'live', next_action: 'UAD export', last_touched: '2026-06-10' });
  writeProjectNode(kb, { slug: 'sb', title: 'Storied & Blessed', status: 'active', next_action: 'Grok art and endpapers', last_touched: '2026-06-22' });
  const file = buildCommandCenter(kb);
  const md = readFileSync(file, 'utf8');
  expect(file).toContain('Command-Center.md');
  expect(md).toMatch(/\| Topic \| Status \| Where it stands \| Last news \|/);
  // Most-recently-touched project appears first
  expect(md.indexOf('[[sb]]')).toBeLessThan(md.indexOf('[[pap]]'));
  expect(md).toContain('endpapers');
});

it('excludes CONFIDENTIAL nodes (case-insensitive) from the dashboard', () => {
  const f = writeProjectNode(kb, { slug: 'secret', title: 'Secret', status: 'active', next_action: 'x', last_touched: '2026-06-28' });
  // flip to lowercase confidential to prove case-insensitivity
  writeFileSync(f, readFileSync(f, 'utf8').replace('classification: PRIVATE', 'classification: confidential'));
  writeProjectNode(kb, { slug: 'shown', title: 'Shown', status: 'active', next_action: 'y', last_touched: '2026-06-28' });
  const md = readFileSync(buildCommandCenter(kb), 'utf8');
  expect(md).not.toContain('[[secret]]');
  expect(md).toContain('[[shown]]');
});

it('preserves an existing neuron-health escalation banner across a regenerate', () => {
  // Simulate neuron-health.sh (03:07) having already spliced a banner into
  // Command-Center.md before this rollup (06:00) regenerates it — this is
  // the exact collision found 2026-09-02: rollup was clobbering the banner.
  writeProjectNode(kb, { slug: 'pap', title: 'Property Appraiser Pro', status: 'live', next_action: 'UAD export', last_touched: '2026-06-10' });
  const file = buildCommandCenter(kb);
  const banner = '<!-- neuron-health-banner -->\n> [!warning] Neuron loop unhealthy (2026-09-02T07:15:33Z)\n> Neuron nightly loop has failed 7 runs in a row (last success: 2026-08-26T07:15:03Z). auto-commit exited 1\n<!-- /neuron-health-banner -->\n\n';
  const original = readFileSync(file, 'utf8');
  const m = original.match(/^---\n[\s\S]*?\n---\n/);
  const withBanner = m ? original.slice(0, m[0].length) + '\n' + banner + original.slice(m[0].length) : banner + original;
  writeFileSync(file, withBanner);

  // Regenerate, as the 06:00 rollup does.
  const md = readFileSync(buildCommandCenter(kb), 'utf8');
  expect(md).toContain('<!-- neuron-health-banner -->');
  expect(md).toContain('Neuron nightly loop has failed 7 runs in a row');
  expect(md).toContain('<!-- /neuron-health-banner -->');
  expect(md).toContain('[[pap]]');
});

it('regenerates cleanly with no banner when none was present', () => {
  writeProjectNode(kb, { slug: 'pap', title: 'Property Appraiser Pro', status: 'live', next_action: 'UAD export', last_touched: '2026-06-10' });
  const md = readFileSync(buildCommandCenter(kb), 'utf8');
  expect(md).not.toContain('neuron-health-banner');
  expect(md).toContain('[[pap]]');
});

// Claude Opus 5.6, 2026-12-22: the page is grouped by kind, with what waits on Giani first.
describe('a page a person can use', () => {
  const now = new Date('2026-12-22T12:00:00');
  const topic = (slug, kind, status, body, touched = '2026-12-22') => writeFileSync(join(kb, 'Projects', `${slug}.md`),
    `---\nclassification: PRIVATE\ntitle: ${slug}\n${kind ? `kind: ${kind}\n` : ''}status: ${status}\nlast_touched: ${touched}\n---\n\n# ${slug}\n\n${body}\n`);
  const build = () => readFileSync(buildCommandCenter(kb, now), 'utf8');
  beforeEach(() => { mkdirSync(join(kb, 'Projects', 'log'), { recursive: true }); });

  it('lists what waits on Giani first, counts unconfirmed items, and leaves agent work out', () => {
    topic('shop', 'venture', 'live', '## Where it stands\n\nSelling | slowly.\n\n## Open items\n\n- [ ] Say yes to PR 9 (giani, since 2026-12-01)\n- [ ] Old ask (giani, not confirmed since 2026-11-01)\n- [ ] Fix the bot (agent, since 2026-12-01)\n- [x] Done ask (giani)\n');
    const md = build();
    expect(md).toContain('## Waits on Giani (1)');
    expect(md).toContain('- [[shop]]: Say yes to PR 9\n');
    expect(md).toContain('1 older items were not confirmed');
    expect(md).not.toMatch(/Old ask|Fix the bot|Done ask/);
    expect(md.indexOf('Waits on Giani')).toBeLessThan(md.indexOf('## Ventures'));
    expect(md).toContain('| [[shop]] | live | Selling / slowly. | 2026-12-22 |');
  });

  it('groups by kind, skips leftovers without one, and puts closed topics last', () => {
    topic('a-venture', 'venture', 'live', ''); topic('an-idea', 'idea', 'idea', ''); topic('old', 'project', 'done', ''); topic('leftover', '', 'live', '');
    const md = build();
    expect(['## Ventures', '## Ideas', '## Closed'].map(h => md.indexOf(h))).toEqual([...['## Ventures', '## Ideas', '## Closed'].map(h => md.indexOf(h))].sort((x, y) => x - y));
    expect(md.indexOf('[[old]]')).toBeGreaterThan(md.indexOf('## Closed'));
    expect(md).not.toContain('leftover');
  });

  it('dates a topic by its history, not by the last rewrite, and asks about quiet ideas', () => {
    topic('boats', 'idea', 'idea', '## Where it stands\n\nTalked about on 2026-10-01, due 2027-05-01.\n');
    topic('trains', 'idea', 'idea', '## Where it stands\n\nFine.\n');
    writeFileSync(join(kb, 'Projects/log/trains.md'), '- 2026-12-22 11:00 | state | Was: x | o:1\n- 2026-12-20 10:00 | said | trains | c:1\n');
    const md = build();
    expect(md).toContain('- [[boats]]: nothing since 2026-10-01.');
    expect(md).toMatch(/\[\[trains\]\].*2026-12-20 \|/);
    expect(md).not.toContain('[[trains]]: nothing since');
  });
});
