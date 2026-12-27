# Runs scripts/build.py on small hand-made feeds in a temporary folder and checks what it writes.
# Run: python3 -I -m unittest discover -s tests
# Catches: an old or legacy score marked fresh, a missing test turned into 0, an inexact name match
# that isn't flagged, and a change to the three fields the Open WebUI menu job reads (id, ii, meta.updated).
# Misses: name patterns the two sites haven't used yet.
import datetime, json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()


def or_model(mid, pin=1.0, pout=2.0, out=('text',)):
    return {'id': mid, 'name': 'Acme: ' + mid.split('/')[1], 'context_length': 100000, 'created': 1798000000,
            'pricing': {'prompt': str(pin / 1e6), 'completion': str(pout / 1e6)},
            'architecture': {'modality': 'text->text', 'input_modalities': ['text'], 'output_modalities': list(out)}}


def aa_model(slug, ii, bench, price=True):
    return {'slug': slug, 'name': slug.title(), 'deprecated': False, 'creator_name': 'Acme', 'intelligence_index': ii,
            'intelligence_index_cost_per_task_usd': 1.5, 'is_open_weights': False, 'size_class': None,
            'context_window_tokens': 100000, 'benchmarks': bench,
            'pricing_usd_per_1m_tokens': {'input': 3, 'output': 9, 'cache_hit': None} if price else {}}


FRESH = {'omniscience_accuracy': 0.7, 'omniscience_non_hallucination': 0.6, 'frontiercode_2_0': 0.4,
         'automation_bench': 0.8, 'gdp_pdf_all_pass': 0.3, 'terminal_bench_4_1': 0.5, 'briefcase_elo': 1500.4,
         'hle_diamond': 0.6}


def dump(obj, path):
    with open(path, 'w') as f:
        json.dump(obj, f)


def build(or_rows, aa_rows, prev=None, coding=None):
    d = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(d, 'data'))
        os.makedirs(os.path.join(d, 'app'))
        os.makedirs(os.path.join(d, 'scripts'))
        shutil.copy(os.path.join(ROOT, 'scripts', 'build.py'), os.path.join(d, 'scripts', 'build.py'))
        dump(or_rows, os.path.join(d, 'data', 'or.json'))
        dump(aa_rows, os.path.join(d, 'data', 'aa.json'))
        if prev is not None:
            dump({'meta': {}, 'rows': prev}, os.path.join(d, 'app', 'models.json'))
        if coding is not None:
            dump(coding, os.path.join(d, 'app', 'coding.json'))
        p = subprocess.run([sys.executable, '-I', 'scripts/build.py'], cwd=d, capture_output=True, text=True)
        if p.returncode:
            raise AssertionError(p.stderr)
        with open(os.path.join(d, 'models.json')) as f:
            doc = json.load(f)
        return doc, {r['id']: r for r in doc['rows']}, p.stdout
    finally:
        shutil.rmtree(d)


class Build(unittest.TestCase):
    def test_fresh_scores_are_the_ones_this_weeks_feed_sent(self):
        _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 50.04, dict(FRESH, lcr=0.9, gdpval=1700, tau2=0.8))])
        a = rows['acme/alpha']
        self.assertEqual(a['ii'], 50.0)
        for k in ('acc', 'honest', 'fc', 'auto', 'gdppdf', 'tb', 'brief', 'hled'):
            self.assertIn(k, a['fr'])
        self.assertEqual((a['acc'], a['honest'], a['fc'], a['auto'], a['gdppdf']), (70.0, 60.0, 40.0, 80.0, 30.0))

    def test_legacy_tests_show_but_are_never_fresh(self):
        _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 50, dict(FRESH, lcr=0.9, gdpval=1700, tau2=0.8))])
        a = rows['acme/alpha']
        self.assertEqual(a['lcr'], 90.0)
        self.assertEqual(a['tool'], 80.0)
        for k in ('lcr', 'tool', 'gdp', 'code', 'gpqa', 'hle'):
            self.assertNotIn(k, a['fr'])

    def test_a_missing_test_stays_missing_not_zero(self):
        _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 50, {'omniscience_accuracy': 0.7})])
        a = rows['acme/alpha']
        self.assertIsNone(a['honest'])
        self.assertIsNone(a['auto'])
        self.assertIsNone(a['rel'])
        self.assertEqual(a['fr'], ['acc'])

    def test_a_real_zero_score_is_kept_as_zero(self):
        _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 5, {'frontiercode_2_0': 0})])
        self.assertEqual(rows['acme/alpha']['fc'], 0.0)
        self.assertIn('fc', rows['acme/alpha']['fr'])

    def test_carried_forward_scores_are_kept_but_not_fresh(self):
        prev = [{'id': 'acme/alpha', 'tool': 70.0, 'auto': 11.0}, {'id': 'acme/gamma', 'acc': 50.0, 'honest': 40.0, 'ii': 33.0}]
        bench = {k: v for k, v in FRESH.items() if k != 'automation_bench'}
        _, rows, _ = build([or_model('acme/alpha'), or_model('acme/gamma')], [aa_model('alpha', 50, bench)], prev=prev)
        a, g = rows['acme/alpha'], rows['acme/gamma']
        self.assertEqual(a['tool'], 70.0)
        self.assertEqual(a['auto'], 11.0)
        self.assertNotIn('auto', a['fr'])
        self.assertEqual(g['acc'], 50.0)
        self.assertNotIn('acc', g.get('fr', []))
        self.assertIsNone(g.get('ii'))  # Smarts is never carried forward

    def test_inexact_matches_and_variants_are_flagged(self):
        orr = [or_model('acme/alpha'), or_model('acme/alpha:free', 0, 0), or_model('acme/alpha:thinking'), or_model('acme/beta-preview')]
        _, rows, out = build(orr, [aa_model('alpha', 50, FRESH), aa_model('beta', 40, FRESH)])
        self.assertEqual(rows['acme/alpha']['mt'], 'exact')
        self.assertNotIn('amb', rows['acme/alpha'])
        self.assertNotIn('amb', rows['acme/alpha:free'])
        self.assertTrue(rows['acme/alpha:thinking']['amb'])
        self.assertEqual(rows['acme/beta-preview']['mt'], 'near')
        self.assertTrue(rows['acme/beta-preview']['amb'])
        self.assertIn('?? acme/beta-preview -> beta (near)', out)

    def test_a_dated_build_never_lends_scores_to_another_build(self):
        aa = aa_model('alpha', 50, FRESH)
        aa['name'] = 'Alpha 1214'
        _, rows, _ = build([or_model('acme/alpha')], [aa])
        self.assertIsNone(rows['acme/alpha'].get('ii'))

    def test_scored_models_that_reach_no_row_are_reported(self):
        _, rows, out = build([or_model('acme/alpha')], [aa_model('alpha', 50, FRESH), aa_model('delta', 44.4, FRESH, price=False)])
        self.assertNotIn('delta', rows)
        self.assertIn('scored by Artificial Analysis but not on the page: 1', out)
        self.assertIn('(delta)', out)

    def test_saved_frontiercode_page_fills_gaps_and_is_fresh_only_this_week(self):
        bench = {k: v for k, v in FRESH.items() if k != 'frontiercode_2_0'}
        old = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
        for date, fresh in ((TODAY, True), (old, False)):
            coding = {'updated': date, 'models': [{'slug': 'alpha', 'name': 'Alpha', 'score': 22.2}]}
            _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 50, bench)], coding=coding)
            self.assertEqual(rows['acme/alpha']['fc'], 22.2)
            self.assertEqual('fc' in rows['acme/alpha']['fr'], fresh)
        coding = {'updated': TODAY, 'models': [{'slug': 'alpha', 'name': 'Alpha', 'score': 22.2}]}
        _, rows, _ = build([or_model('acme/alpha')], [aa_model('alpha', 50, FRESH)], coding=coding)
        self.assertEqual(rows['acme/alpha']['fc'], 40.0)  # the feed's own score wins

    def test_the_fields_the_open_webui_menu_job_reads_keep_their_shape(self):
        doc, rows, _ = build([or_model('acme/alpha'), or_model('acme/zeta')], [aa_model('alpha', 50.26, FRESH)])
        self.assertEqual(doc['meta']['updated'], TODAY)
        self.assertIsInstance(doc['rows'], list)
        self.assertEqual(rows['acme/alpha']['ii'], 50.3)
        self.assertIsNone(rows['acme/zeta'].get('ii'))
        self.assertEqual(rows['acme/alpha']['id'], 'acme/alpha')


if __name__ == '__main__':
    unittest.main()
