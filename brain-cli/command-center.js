import { writeFileSync, readFileSync, existsSync } from 'fs';
import { join } from 'path';
import { readProjectNodes } from './projects.js';
import { ownerName } from './lib/owner.js';

// Same delimiters as knowledge-base/scripts/neuron-health.sh's BANNER_START/END —
// that script splices an escalation banner into Command-Center.md at 03:07 when
// the nightly loop has failed repeatedly. This rollup runs at 06:00 and used to
// clobber the whole file with writeFileSync, silently wiping the banner every
// morning (found 2026-09-02). Read any existing banner out of the file before
// regenerating, then re-inject it in the same spot neuron-health.sh puts it:
// right after the frontmatter.
const BANNER_START = '<!-- neuron-health-banner -->';
const BANNER_END = '<!-- /neuron-health-banner -->';

function extractBanner(existingMd) {
  const start = existingMd.indexOf(BANNER_START);
  if (start === -1) return '';
  const endMarker = existingMd.indexOf(BANNER_END, start);
  if (endMarker === -1) return '';
  const end = endMarker + BANNER_END.length;
  // Include one trailing blank line if present, mirroring neuron-health.sh's own banner block.
  let sliceEnd = end;
  if (existingMd.slice(end, end + 2) === '\n\n') sliceEnd = end + 2;
  else if (existingMd[end] === '\n') sliceEnd = end + 1;
  return existingMd.slice(start, sliceEnd);
}

// Claude Opus 5.6, 2026-12-22: the page is for a person now, not one long table. The owner asked for one Command Center they can
// read: what waits on him first, then topics by kind with one short line each. The full text lives in the notes and in
// `center.py ask`. Before, every row held the whole next_action and blocker, up to 900 characters.
const KINDS = [['venture', 'Ventures'], ['project', 'Projects'], ['idea', 'Ideas'], ['task', 'Tasks'], ['process', 'Processes']];
const CLOSED = ['done', 'dropped', 'archived'];

const cell = (s, n) => {
  const t = String(s || '').replace(/<!--.*?-->/g, '').replace(/\|/g, '/').replace(/\s+/g, ' ').trim();
  return t.length <= n ? t : t.slice(0, n - 3).replace(/\s+\S*$/, '') + '...';
};

function section(body, head) {
  const m = body.match(new RegExp(`^## ${head}[ \\t]*\\n([\\s\\S]*?)(?=^## |^<!-- auto:|$(?![\\s\\S]))`, 'm'));
  return m ? m[1].trim() : '';
}

// The date something last happened. last_touched also moves when an agent rewrites a note, so the history wins, then the
// newest past date in the written state.
function lastNews(kbDir, node, state, today) {
  const log = join(kbDir, 'Projects', 'log', `${node.slug}.md`);
  const line = existsSync(log) && readFileSync(log, 'utf8').split('\n')
    .find(l => /^- \d{4}-\d\d-\d\d \d\d:\d\d \| /.test(l) && !/ \| [os]:\S+$/.test(l));
  if (line) return line.slice(2, 12);
  const dates = (state.match(/\d{4}-\d\d-\d\d/g) || []).filter(d => d <= today).sort();
  return dates.pop() || node.data.last_touched || '';
}

export function buildCommandCenter(kbDir, now = new Date()) {
  const owner = ownerName(kbDir), esc = owner.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const mine = new RegExp(`\\(${esc}\\b`, 'i'), tail = new RegExp(`\\s*\\(${esc}\\b.*$`, 'i');
  const day = n => new Date(now.getTime() - n * 864e5).toLocaleDateString('en-CA');
  let nodes = readProjectNodes(kbDir)
    .filter(n => String(n.data.classification || 'PRIVATE').toUpperCase() !== 'CONFIDENTIAL');
  // Notes without a kind are leftovers folded into a topic. Before any note has one, all of them show.
  if (nodes.some(n => n.data.kind)) nodes = nodes.filter(n => n.data.kind);
  const topics = nodes.map(n => {
    const state = section(n.body, 'Where it stands');
    const first = state.split('\n').find(l => l.trim()) || n.data.next_action;
    return {
      ...n, kind: n.data.kind || 'project', status: n.data.status || '', news: lastNews(kbDir, n, state, day(0)),
      text: cell(String(first || '').replace(/^- /, ''), 150),
      waits: section(n.body, 'Open items').split('\n').filter(l => /^\s*- \[ \]/.test(l) && mine.test(l)),
    };
  }).sort((a, b) => b.news.localeCompare(a.news) || a.slug.localeCompare(b.slug));

  const live = topics.filter(t => !CLOSED.includes(t.status));
  const sure = live.map(t => ({ ...t, waits: t.waits.filter(l => !l.includes('not confirmed')) })).filter(t => t.waits.length);
  const count = sure.reduce((n, t) => n + t.waits.length, 0);
  const old = live.reduce((n, t) => n + t.waits.length, 0) - count;
  const waiting = sure.flatMap(t => [
    ...t.waits.slice(0, 2).map(l => `- [[${t.slug}]]: ${cell(l.replace(/^\s*- \[ \]\s*/, '').replace(tail, ''), 140)}`),
    ...(t.waits.length > 2 ? [`- [[${t.slug}]]: ${t.waits.length - 2} more in the note`] : []),
  ]);
  const still = live.filter(t => ['idea', 'task'].includes(t.kind) && t.news && t.news < day(45)).reverse().slice(0, 5);
  const table = rows => ['| Topic | Status | Where it stands | Last news |', '|---|---|---|---|',
    ...rows.map(t => `| [[${t.slug}]] | ${cell(t.status, 30)} | ${t.text} | ${t.news} |`), ''];

  const file = join(kbDir, 'Command-Center.md');
  const banner = existsSync(file) ? extractBanner(readFileSync(file, 'utf8')) : '';
  const md = [
    '---', 'classification: PRIVATE', 'type: dashboard', '---', '',
    ...(banner ? [banner.replace(/\n+$/, '')] : []),
    '', '# Command Center', '',
    '> Generated from Projects/ every morning. Edit the notes, not this page. For the full story of one topic: `python3 ~/knowledge-base/scripts/center.py ask "<topic>"`.', '',
    ...(waiting.length ? [`## Waits on ${owner} (${count})`, '', ...waiting, ...(old ? ['', `${old} older items were not confirmed lately. They are in the notes.`] : []), ''] : []),
    ...(still.length ? ['## Still want this?', '', ...still.map(t => `- [[${t.slug}]]: nothing since ${t.news}. ${t.text}`), ''] : []),
    ...KINDS.flatMap(([k, name]) => {
      const rows = live.filter(t => t.kind === k || (k === 'project' && !KINDS.some(x => x[0] === t.kind)));
      return rows.length ? [`## ${name}`, '', ...table(rows)] : [];
    }),
    ...(topics.length > live.length ? ['## Closed', '', ...table(topics.filter(t => CLOSED.includes(t.status)))] : []),
  ].join('\n');
  writeFileSync(file, md);
  return file;
}
