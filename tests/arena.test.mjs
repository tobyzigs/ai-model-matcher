// The page's Arena code, run against good and bad feeds. Run: node --test tests/
// It takes addArena out of src/index.html and runs it with a stand-in page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const html = fs.readFileSync(new URL('../src/index.html', import.meta.url), 'utf8');
const escAt = html.indexOf('function esc(');
const src =
	html.slice(escAt, html.indexOf('\n', escAt)) +
	'\n' +
	html.slice(html.indexOf('function cleanArena('), html.indexOf('function renderRadar('));
const run = (ad, rows, bestfor = '') => {
	const els = { prov: { options: [], insertAdjacentHTML() {} }, bestfor: { html: '', insertAdjacentHTML(_, h) { this.html += h; } }, bestforbox: { hidden: true } };
	const state = { bestfor };
	const out = new Function('rows', '$', 'state', 'let ARENA=null;' + src + '\naddArena(AD);fixBestFor();return ARENA;'.replace('AD', JSON.stringify(ad)))(rows, (id) => els[id], state);
	return { ARENA: out, rows, els, state };
};
const cats = [{ id: 'overall', t: 'Overall' }, { id: 'art', t: 'Art' }];

test('scores must be finite numbers for known categories', () => {
	const rows = [];
	run({ cats, models: [
		{ n: 'A', org: 'X', s: { overall: '<img src=x onerror=alert(1)>' } },
		{ n: 'B', org: 'X', s: { overall: 1300, art: '<b>9</b>', bogus: 5 } },
		{ n: 'C', org: 'X', s: { overall: Infinity } },
		{ n: 'D', org: 'X', s: { overall: 1250.6, art: 1201 } },
	] }, rows);
	assert.deepEqual(rows.map((r) => r.model), ['B', 'D']);
	assert.deepEqual(rows[0].ar, { overall: 1300 });
	assert.deepEqual(rows[1].ar, { overall: 1251, art: 1201 });
});

test('bad category ids are dropped, and a feed without overall is refused', () => {
	const rows = [];
	const r = run({ cats: [{ id: 'overall', t: 'Overall' }, { id: '"><script>', t: 'X' }], models: [{ n: 'A', org: 'X', s: { overall: 1 } }] }, rows);
	assert.equal(r.ARENA.cats.length, 1);
	assert.equal(run({ cats: [{ id: 'art', t: 'Art' }], models: [{ n: 'A', s: { art: 1 } }] }, []).ARENA, null);
});

test('a saved Best for choice is cleared when the feed is missing or lacks it', () => {
	assert.equal(run(null, [], 'art').state.bestfor, '');
	assert.equal(run(null, [], 'art').els.bestforbox.hidden, true);
	const good = run({ cats, models: [{ n: 'A', org: 'X', s: { overall: 1, art: 2 } }] }, [], 'art');
	assert.equal(good.state.bestfor, 'art');
	assert.equal(good.els.bestforbox.hidden, false);
	assert.equal(run({ cats, models: [{ n: 'A', org: 'X', s: { overall: 1 } }] }, [], 'portraits').state.bestfor, '');
});

test('matched models get scores; unmatched ones are added as rows', () => {
	const rows = [{ model: 'Muse Image', isImg: true }];
	const ad = { cats, models: [{ n: 'Muse Image', aa: 'Muse Image', org: 'Meta', s: { overall: 1265, art: 1253 } }, { n: 'Reve 2.1', aa: null, org: 'Reve', s: { overall: 1302 } }] };
	const r = run(ad, rows);
	assert.equal(rows[0].ar.art, 1253);
	assert.equal(rows.length, 2);
	assert.equal(rows[1].model, 'Reve 2.1');
	assert.equal(rows[1].arOnly, true);
	assert.ok(r.ARENA);
	assert.match(r.els.bestfor.html, /value="art"/);
	assert.doesNotMatch(r.els.bestfor.html, /value="overall"/);
});

test('a missing or broken feed changes nothing', () => {
	for (const ad of [null, {}, { cats: 'x', models: [] }, { cats, models: 'x' }]) {
		const rows = [{ model: 'A', isImg: true }];
		const r = run(ad, rows);
		assert.equal(r.ARENA, null);
		assert.equal(rows.length, 1);
	}
});

test('bad model entries are skipped', () => {
	const rows = [];
	run({ cats, models: [null, { n: 5, s: {} }, { n: 'X', s: null }, { n: '<b>Y</b>', org: '<i>', s: { overall: 1 } }] }, rows);
	assert.equal(rows.length, 1);
	assert.equal(rows[0].model, '<b>Y</b>');
});
