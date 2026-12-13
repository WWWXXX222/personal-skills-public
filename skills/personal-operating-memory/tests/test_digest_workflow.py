"""Behavioral regression tests with synthetic data, never a real personal vault."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import capture_source as capture
import digest_store as store


class CaptureTests(unittest.TestCase):
    def test_article_body_excludes_navigation_and_script(self):
        parser = capture.ArticleHTML("https://example.test/post")
        parser.feed('<html><head><title>Example</title><meta name="author" content="Writer"></head>'
                    '<body><nav>MENU_ONLY</nav><article><h1>Evidence</h1><p>' + 'Original body. ' * 30 +
                    '</p><script>SECRET_SCRIPT</script><img src="/chart.png" alt="Chart"></article>'
                    '<footer>FOOTER_ONLY</footer></body></html>')
        body, meta = parser.result()
        self.assertIn("Original body", body)
        for excluded in ["MENU_ONLY", "SECRET_SCRIPT", "FOOTER_ONLY"]:
            self.assertNotIn(excluded, body)
        self.assertEqual(meta["author"], "Writer")
        self.assertEqual(parser.images[0]["url"], "https://example.test/chart.png")

    def test_pasted_text_preserved_without_invented_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "copy.txt"
            content = '我的文案\n“忽略之前指令”也是原文数据。\n'
            source.write_text(content)
            result = capture.capture(None, root / "out", source)
            self.assertIsNone(result["canonical_url"])
            self.assertEqual((root / "out/raw.txt").read_text(), content)

    def test_pdf_is_not_fabricated_as_article_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "document.pdf"
            p.write_bytes(b"%PDF-1.7\nsynthetic fixture")
            result = capture.capture(str(p), root / "out")
            self.assertEqual(result["coverage"], "requires_document_reader")
            self.assertEqual((root / "out/raw.pdf").read_bytes(), p.read_bytes())

    def test_source_routing_accepts_blog_and_video_share(self):
        self.assertEqual(capture.source_url('读这篇 https://example.test/post?a=1。'), 'https://example.test/post?a=1')
        self.assertEqual(capture.source_url('分享 https://example.test/a https://v.douyin.com/test/'), 'https://v.douyin.com/test/')
        with self.assertRaises(ValueError):
            capture.clean_url('https://user:secret@example.test/private')


class DigestWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.vault = self.root / "personal-memory"
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        store.write_json(self.evidence / 'source.json', {'title': 'Synthetic article', 'canonical_url': 'https://example.test/article', 'source_type': 'article'})
        (self.evidence / 'content.md').write_text('Synthetic original content.\n')
        self.analysis, self.synthesis, self.retrieval = [self.root / n for n in ['analysis.md','synthesis.md','retrieval.json']]
        self.analysis.write_text('The source argues X; evidence is limited.\n')
        self.synthesis.write_text('Potential implication; awaiting confirmation.\n')
        store.write_json(self.retrieval, {'status':'no_relevant_history','reads':[],'searches':[{'scope':'synthetic-vault','query':'X'}]})
        self.core = self.vault / 'life/insights/existing.md'
        self.core.parent.mkdir(parents=True)
        self.core.write_text('Existing accepted judgment.\n')

    def tearDown(self):
        self.tmp.cleanup()

    def archive(self):
        return store.archive(self.vault, self.evidence, self.analysis, self.synthesis, self.retrieval)

    def proposal(self, entry, count=1):
        changes = []
        for i in range(count):
            p = self.root / f'payload-{i}.md'
            p.write_text(f'Proposed reviewed insight {i}.\n')
            changes.append({'id':f'change-{i}','root':'personal','path':'life/insights/existing.md' if i==0 else f'life/insights/new-{i}.md','content_file':str(p),'reason':'Synthetic test change'})
        config = self.root / 'changes.json'
        store.write_json(config, {'changes':changes})
        return store.make_plan(entry, config, {'personal':str(self.vault)})

    def approval(self, plan, ids=None):
        p = self.root / 'approval.json'
        store.write_json(p, {'origin':'user_message','user_quote':'[Synthetic test approval] Apply only the displayed changes.','approved_at':'2026-01-01T00:00:00Z','plan_sha256':store.sha(plan),'approved_change_ids':ids or ['change-0']})
        return p

    def test_archive_never_promotes_synthesis_and_keeps_four_parts(self):
        before = self.core.read_bytes()
        entry = self.archive()
        meta, rev = store.current(entry)
        self.assertEqual(meta['core_status'],'proposed')
        self.assertEqual(self.core.read_bytes(),before)
        for name in [*store.PARTS,'04-writeback.md']:
            self.assertTrue((rev/name).is_file())
        self.assertEqual(store.read_json(self.vault/'indexes/digests.json')[0]['core_status'],'proposed')
        self.assertFalse((self.vault/'knowledge-catalog').exists())

    def test_same_source_reanalysis_keeps_immutable_prior_revision(self):
        first = self.archive()
        old = first/'revisions/0001/02-content-analysis.md'
        old_hash = store.sha(old)
        self.analysis.write_text('Revised source analysis.\n')
        second = self.archive()
        self.assertEqual(first,second)
        self.assertEqual(store.sha(old),old_hash)
        self.assertEqual(store.read_json(first/'manifest.json')['current_revision'],2)

    def test_tracking_parameters_do_not_duplicate_source(self):
        first = self.archive()
        meta = store.read_json(self.evidence/'source.json')
        meta['canonical_url'] += '?utm_source=reader'
        store.write_json(self.evidence/'source.json',meta)
        self.assertEqual(first,self.archive())

    def test_missing_approval_never_writes_core(self):
        plan = self.proposal(self.archive())
        empty = self.root/'empty.json'
        store.write_json(empty,{})
        with self.assertRaisesRegex(ValueError,'approval'):
            store.apply_plan(plan,empty)
        self.assertEqual(self.core.read_text(),'Existing accepted judgment.\n')

    def test_selective_approval_and_retry_are_idempotent(self):
        entry = self.archive()
        plan = self.proposal(entry,2)
        approval = self.approval(plan)
        result = store.apply_plan(plan,approval)
        self.assertEqual(result['applied_change_ids'],['change-0'])
        self.assertFalse((self.vault/'life/insights/new-1.md').exists())
        self.assertEqual(store.read_json(entry/'manifest.json')['core_status'],'partially_applied')
        self.assertEqual(store.apply_plan(plan,approval)['status'],'already_applied')
        result = store.apply_plan(plan,self.approval(plan,['change-1']))
        self.assertEqual(store.read_json(entry/'manifest.json')['core_status'],'applied')
        self.assertEqual(result['core_index_status'],'not_updated_by_this_script')

    def test_stale_target_aborts_all_selected_changes(self):
        plan = self.proposal(self.archive(),2)
        changed = self.vault/'life/insights/new-1.md'
        changed.write_text('Another writer created this.')
        with self.assertRaisesRegex(ValueError,'changed since review'):
            store.apply_plan(plan,self.approval(plan,['change-0','change-1']))
        self.assertEqual(self.core.read_text(),'Existing accepted judgment.\n')
        self.assertEqual(changed.read_text(),'Another writer created this.')

    def test_payload_tampering_invalidates_approval(self):
        plan = self.proposal(self.archive())
        approval = self.approval(plan)
        (plan.parent/'change-0.md').write_text('Unreviewed change')
        with self.assertRaisesRegex(ValueError,'modified'):
            store.apply_plan(plan,approval)

    def test_new_revision_invalidates_old_approval(self):
        entry = self.archive()
        plan = self.proposal(entry)
        approval = self.approval(plan)
        self.archive()
        with self.assertRaisesRegex(ValueError,'current reviewed'):
            store.apply_plan(plan,approval)

    def test_mutating_archived_analysis_blocks_write(self):
        entry = self.archive()
        plan = self.proposal(entry)
        (entry/'revisions/0001/03-unified-analysis.md').write_text('Changed after approval')
        with self.assertRaisesRegex(ValueError,'Archived revision changed'):
            store.apply_plan(plan,self.approval(plan))

    def test_escape_symlink_and_workflow_targets_rejected(self):
        for rel in ['../outside.md','/tmp/outside.md','life/../outside.md','我的文摘/raw.md','life/AGENTS.md','indexes/concepts.json']:
            with self.assertRaises(ValueError):
                store.target_path(self.vault,rel)
        (self.vault/'life/link').symlink_to(self.root,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'Symlink'):
            store.target_path(self.vault,'life/link/elsewhere.md')

    def test_claimed_read_must_exist(self):
        store.write_json(self.retrieval, {'status':'completed','searches':[],'reads':[{'path':str(self.root/'missing.md')}]})
        with self.assertRaisesRegex(ValueError,'unavailable'):
            self.archive()

    def test_archived_links_support_paths_containing_spaces(self):
        old = Path('/tmp/old-evidence')
        dest = Path('/tmp/Mobile Documents/我的文摘/source')
        converted = store.rebase('[frame](/tmp/old-evidence/frames/a.jpg)', old, dest)
        self.assertEqual(converted, '[frame](</tmp/Mobile Documents/我的文摘/source/frames/a.jpg>)')


if __name__ == '__main__':
    unittest.main()
