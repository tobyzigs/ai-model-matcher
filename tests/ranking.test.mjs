// The page's ranking rules, run as they are. Run: node --test tests/
// It takes the block between RANK-BEGIN and RANK-END out of src/index.html.
// Catches: a missing score read as 0, an old score used to rank, one model counted several times in the
// coverage gate, price outranking quality, mixed cost units, and paid or tool-only models in the free chat list.
// Misses: how the table and cards look (tests/browser_checks.py covers the page).
// Expected orders below are worked out by hand from docs/specs/rankings.md, not by the code.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../src/index.html', import.meta.url), 'utf8');
const src = html.slice(html.indexOf('// RANK-BEGIN'), html.indexOf('// RANK-END'));
const R = new Function(src + '\nreturn {PROJECTS,gate,rankProject,fitText,fitSrc,gateNote,bestValue,isFreeChat,rankFree,relFresh,GATE_MIN,GATE_TOP};')();
const P = (id) => R.PROJECTS.find((p) => p.id === id);
const ids = (list) => list.map((r) => r.id);
// A text model. fresh lists which of its scores this week's feed sent.
const m = (id, ii, extra = {}, fresh = Object.keys(extra)) => ({ id, aa: id, ii, pin: 1, pout: 1, blend: 1, inm: ['text'], outm: ['text'], fr: fresh, ...extra });
const many = (n, f) => Array.from({ length: n }, (_, i) => f(i));

test('every project has its own id, and a model with no scores gets no specialist score', () => {
	assert.equal(new Set(R.PROJECTS.map((p) => p.id)).size, R.PROJECTS.length);
	assert.equal(R.PROJECTS.length, 17);
	for (const p of R.PROJECTS.filter((p) => p.spec)) assert.equal(p.spec({ id: 'x' }), null, p.id);
});

test('gate: on with 12 of the top 20 tested, off with 11', () => {
	const pool = (tested) => many(25, (i) => m('m' + i, 60 - i, i < tested ? { auto: 50 } : {}));
	assert.deepEqual(R.gate(P('agents'), pool(12)), { on: true, have: 12, of: 20 });
	assert.deepEqual(R.gate(P('agents'), pool(11)), { on: false, have: 11, of: 20 });
});

test('gate: one model sold as several listings counts once', () => {
	const copies = many(15, (i) => ({ ...m('tested:' + i, 70, { auto: 50 }), aa: 'tested' }));
	const others = many(19, (i) => m('o' + i, 60 - i));
	assert.deepEqual(R.gate(P('agents'), [...copies, ...others]), { on: false, have: 1, of: 20 });
});

test('gate: only models that can do the job count, and only the 20 smartest', () => {
	const cant = many(20, (i) => m('text' + i, 90 - i, { vis: 80 }));
	const can = many(13, (i) => ({ ...m('img' + i, 50 - i, i < 12 ? { vis: 60 } : {}), inm: ['text', 'image'] }));
	assert.deepEqual(R.gate(P('webdesign'), [...cant, ...can]), { on: true, have: 12, of: 13 });
	const low = many(30, (i) => m('m' + i, 60 - i, i >= 18 ? { auto: 50 } : {}));
	assert.deepEqual(R.gate(P('agents'), low), { on: false, have: 2, of: 20 });
});

test('gate: a score this week\'s feed did not send does not count, and a project with no test has no gate', () => {
	const stale = many(20, (i) => m('m' + i, 60 - i, { auto: 50 }, []));
	assert.deepEqual(R.gate(P('agents'), stale), { on: false, have: 0, of: 20 });
	const noList = many(20, (i) => ({ ...m('m' + i, 60 - i, { auto: 50 }), fr: undefined }));
	assert.equal(R.gate(P('agents'), noList).on, false);
	assert.deepEqual(R.gate(P('copy'), stale), { on: false, have: 0, of: 0 });
});

test('reliability needs both of its parts to be current', () => {
	assert.equal(R.relFresh(m('a', 50, { acc: 70, honest: 61 })), 65.5);
	assert.equal(R.relFresh(m('a', 50, { acc: 70, honest: 61 }, ['acc'])), null);
	assert.equal(R.relFresh(m('a', 50, { acc: 70 })), null);
});

test('gate on: inside a tier the specialist score decides; a missing score goes last and is not a 0', () => {
	const list = [m('untested', 60), m('zero', 57, { auto: 0 }), m('good', 55, { auto: 80 }), m('lower-tier', 50, { auto: 99 })];
	const out = R.rankProject(P('agents'), list, { on: true });
	assert.deepEqual(ids(out), ['good', 'zero', 'untested', 'lower-tier']);
	assert.equal(out[2]._spec, null);
	assert.equal(out[1]._spec, 0);
	assert.deepEqual(out.map((r) => r._tier), [1, 1, 1, 2]);
	assert.equal(R.fitText(P('agents'), out[2], { on: true }), 'Smarts 60.0 · no Automations score');
	assert.equal(R.fitText(P('agents'), out[0], { on: true }), 'Smarts 55.0 · Automations 80.0');
});

test('gate off: the same list ranks by smarts, and the label says so', () => {
	const list = [m('good', 55, { auto: 80 }), m('untested', 60), m('zero', 57, { auto: 0 })];
	const G = { on: false, have: 2, of: 20 };
	assert.deepEqual(ids(R.rankProject(P('agents'), list, G)), ['untested', 'zero', 'good']);
	assert.equal(R.fitSrc(P('agents'), G), 'General smarts (Automations: 2 of top 20 tested)');
	assert.match(R.gateNote(P('agents'), G), /general smarts for now: only 2 of the top 20/);
	assert.equal(R.fitSrc(P('copy'), { on: false, have: 0, of: 0 }), 'General smarts (AA Intelligence Index)');
});

test('an old score never ranks, even with the gate on', () => {
	const list = [m('old-high', 55, { auto: 99 }, []), m('fresh-low', 55.5, { auto: 10 })];
	assert.deepEqual(ids(R.rankProject(P('agents'), list, { on: true })), ['fresh-low', 'old-high']);
});

test('price only breaks ties: a smarter, pricier model beats a cheaper one', () => {
	const list = [{ ...m('cheap', 58), blend: 0.1 }, { ...m('pricey', 60), blend: 50 }, { ...m('tie-cheap', 58), blend: 0.05 }];
	assert.deepEqual(ids(R.rankProject(P('complex'), list, { on: false })), ['pricey', 'tie-cheap', 'cheap']);
});

test('quick questions: 25 or more is top tier, then cheapest first', () => {
	const list = [{ ...m('smart', 60), blend: 20 }, { ...m('ok', 25), blend: 0.2 }, { ...m('weak', 20), blend: 0.01 }, { ...m('mid', 40), blend: 2 }, { ...m('just-under', 24.9), blend: 0.001 }];
	const out = R.rankProject(P('basic'), list, { on: false });
	assert.deepEqual(ids(out), ['ok', 'mid', 'smart', 'just-under', 'weak']);
	assert.deepEqual(out.map((r) => r._tier), [1, 1, 1, 2, 2]);
});

test('a model with no current smarts score is Unranked and comes last', () => {
	const list = [{ ...m('untested', null, { auto: 90 }), blend: 0 }, m('tested', 30, { auto: 5 })];
	const out = R.rankProject(P('agents'), list, { on: true });
	assert.deepEqual(ids(out), ['tested', 'untested']);
	assert.equal(out[1]._tier, 5);
	assert.equal(R.fitText(P('agents'), out[1], { on: true }), 'no current test');
});

test('best value compares costs in one unit', () => {
	const a = { ...m('a', 60), blend: 5, cpt: 9 }, b = { ...m('b', 59), blend: 8, cpt: 2 }, c = { ...m('c', 40), blend: 0.1, cpt: 0.1 };
	let list = R.rankProject(P('complex'), [a, b, c], { on: false });
	assert.deepEqual([R.bestValue(list).r.id, R.bestValue(list).unit], ['b', 'task']);
	const b2 = { ...b, cpt: null };
	list = R.rankProject(P('complex'), [a, b2, c], { on: false });
	assert.deepEqual([R.bestValue(list).r.id, R.bestValue(list).unit], ['a', 'tokens']);
	assert.equal(R.bestValue(R.rankProject(P('complex'), [{ ...m('free', 60), blend: 0 }], { on: false })), null);
});

test('free chat: truly $0, text chat only, no routers or tool-only models', () => {
	const free = (id, o = {}) => ({ id, pin: 0, pout: 0, inm: ['text'], outm: ['text'], ...o });
	assert.equal(R.isFreeChat(free('acme/chat:free')), true);
	assert.equal(R.isFreeChat(free('acme/vision:free', { inm: ['text', 'image'] })), true);
	assert.equal(R.isFreeChat(free('acme/chat', { pin: 0.0000001 })), false);
	assert.equal(R.isFreeChat(free('acme/chat', { pout: null })), false);
	assert.equal(R.isFreeChat(free('scaledown/toolcall-fast:free')), false);
	assert.equal(R.isFreeChat(free('openrouter/auto')), false);
	assert.equal(R.isFreeChat(free('acme/free-router:free')), false);
	assert.equal(R.isFreeChat(free('google/lyria-4', { outm: ['text', 'audio'] })), false);
	assert.equal(R.isFreeChat(free('acme/embed-3:free')), false);
	assert.equal(R.isFreeChat(free('acme/draw:free', { isImg: true })), false);
	assert.equal(R.isFreeChat(free('Midjourney', { sub: true })), false);
});

test('free chat: recommended first, then tested below 25, then unranked newest first', () => {
	const out = R.rankFree([{ id: 'old-untested', created: 1 }, { id: 'weak', ii: 12.5 }, { id: 'new-untested', created: 9 }, { id: 'good', ii: 30 }, { id: 'best', ii: 41 }]);
	assert.deepEqual(ids(out), ['best', 'good', 'weak', 'new-untested', 'old-untested']);
	assert.deepEqual(out.map((r) => r._fq), [1, 1, 2, 3, 3]);
});

test('the published data ranks every text project without a missing score becoming a number', () => {
	const rows = JSON.parse(fs.readFileSync(new URL('../app/models.json', import.meta.url), 'utf8')).rows.map((r) => ({ ...r, blend: r.pin != null && r.pout != null ? (3 * r.pin + r.pout) / 4 : null }));
	for (const p of R.PROJECTS.filter((p) => !p.img)) {
		const pool = rows.filter((r) => !p.need || p.need(r));
		const G = R.gate(p, rows);
		const out = R.rankProject(p, pool.map((r) => ({ ...r })), G);
		assert.equal(out.length, pool.length, p.id);
		for (const r of out) {
			if (r.ii == null) assert.equal(r._tier, 5, p.id + ' ' + r.id);
			if (r._spec != null) assert.ok(r.fr.length > 0, p.id + ' ' + r.id);
		}
		const tiers = out.map((r) => r._tier);
		assert.deepEqual(tiers, [...tiers].sort((a, b) => a - b), p.id);
	}
});
