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
	html.slice(html.indexOf('function addArena('), html.indexOf('function renderRadar('));
const run = (ad, rows) => {
	const els = { prov: { options: [], insertAdjacentHTML() {} }, bestfor: { html: '', insertAdjacentHTML(_, h) { this.html += h; } } };
	const out = new Function('rows', '$', 'let ARENA=null;' + src + '\naddArena(AD);return ARENA;'.replace('AD', JSON.stringify(ad)))(rows, (id) => els[id]);
	return { ARENA: out, rows, els };
};
const cats = [{ id: 'overall', t: 'Overall' }, { id: 'art', t: 'Art' }];

test('matched models get scores; unmatched ones are added as rows', () => {
	const rows = [{ model: 'Muse Image', isImg: true }];
	const ad = { cats, models: [{ n: 'Muse Image', aa: 'Muse Image', org: 'Meta', s: { overall: 1265, art: 1253 } }, { n: 'Reve 2.1', aa: null, org: 'Reve', s: { overall: 1302 } }] };
	const r = run(ad, rows);
	assert.equal(rows[0].ar.art, 1253);
	assert.equal(rows.length, 2);
	assert.equal(rows[1].model, 'Reve 2.1');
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
