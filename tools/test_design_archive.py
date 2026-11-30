"""Recovery and failure checks for the real archive, using isolated tiny fixtures."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import design_archive as da
import blender_workspace as bw


class DesignArchiveTests(unittest.TestCase):
    def setUp(self):
        # Test work is inside the existing excluded cache; it is not a design topic.
        cache = da.ROOT/'out/ship_design/tool_cache/design_archive_tests'
        cache.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=cache)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        store = self.root/'assets/design'
        store.mkdir(parents=True)
        config = {
            'minimum_free_gib': 0, 'discover_editable_out_topics': True,
            'editable_extensions': ['.blend'],
            'sources': [{'path': 'out/ships', 'topic': 'ships'},
                        {'path': 'assets', 'topic': 'shared'},
                        {'path': '.gitignore', 'topic': 'shared'}],
            'excluded_directory_names': ['tool_cache'],
            'excluded_file_names': [], 'excluded_extensions': ['.exe']}
        (store/'archive_config.json').write_text(json.dumps(config), encoding='utf8')
        self.rel = 'out/ships/model.blend'
        self.model = self.root/self.rel
        self.model.parent.mkdir(parents=True)
        self.model.write_bytes(b'original authoring scene')
        self.archive = da.Archive(self.root)
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_history_restore_and_deleted_source(self):
        first = self.archive.snapshot()
        self.model.write_bytes(b'new manual geometry and UV')
        self.archive.snapshot(fast=True)
        self.model.unlink()
        self.archive.snapshot(fast=True)
        self.assertEqual(self.archive.verify(True)['file_versions'], 2)
        old_dest = self.root/'restored_old'
        self.archive.restore(old_dest, first['manifest'])
        self.assertEqual((old_dest/self.rel).read_bytes(), b'original authoring scene')
        new_dest = self.root/'restored_current'
        self.archive.restore(new_dest)
        self.assertEqual((new_dest/self.rel).read_bytes(), b'new manual geometry and UV')
        self.assertFalse(self.archive.latest()[1][self.rel]['workspace_present'])
        self.assertFalse(self.model.exists())

    def test_unchanged_work_does_not_duplicate_snapshots(self):
        first = self.archive.snapshot()
        second = self.archive.snapshot(fast=True)
        self.assertEqual(first['manifest'], second['manifest'])
        self.assertEqual(second['changed'], 0)

    def test_corruption_is_reported_not_blessed_as_new_baseline(self):
        self.archive.snapshot()
        self.archive.current_path(self.rel).write_bytes(b'corrupted backup')
        with self.assertRaises(RuntimeError): self.archive.verify()
        with self.assertRaises(RuntimeError): self.archive.snapshot(fast=True)
        self.assertEqual(self.model.read_bytes(), b'original authoring scene')

    def test_failed_copy_keeps_previous_file(self):
        target = self.root/'previous.blend'
        target.write_bytes(b'keep me')
        with self.assertRaises(RuntimeError):
            da.verified_copy(self.model, target, '0'*64)
        self.assertEqual(target.read_bytes(), b'keep me')
        self.assertEqual(list(self.root.glob('*.partial')), [])

    def test_interrupted_checkpoint_remains_recoverable(self):
        other = self.model.with_name('z.blend')
        other.write_bytes(b'second original')
        first = self.archive.snapshot()
        self.model.write_bytes(b'new model')
        other.write_bytes(b'second new')
        copy = da.verified_copy
        def fail_on_other(source, target, expected):
            if source == other: raise OSError('simulated interrupted write')
            return copy(source, target, expected)
        with patch.object(da, 'verified_copy', side_effect=fail_on_other):
            with self.assertRaises(OSError): self.archive.snapshot(fast=True)
        self.assertEqual(self.archive.latest()[0]['manifest'], first['manifest'])
        self.archive.verify()
        self.archive.restore(self.root/'old_after_failure')
        self.assertEqual((self.root/'old_after_failure'/self.rel).read_bytes(), b'original authoring scene')
        self.archive.snapshot(fast=True)
        self.archive.verify(True)

    def test_path_safety_and_existing_destination(self):
        self.archive.snapshot()
        for rel in ('../outside', 'C:/outside', '/outside', 'out/../tools', 'out/thing:stream'):
            with self.assertRaises(ValueError): da.safe_path(self.root, rel)
        with self.assertRaises(ValueError): self.archive.restore(self.root)
        with self.assertRaises(ValueError): self.archive.restore(self.archive.store/'bad')
        self.archive.restore(self.root/'restored')
        with self.assertRaises(FileExistsError): self.archive.restore(self.root/'restored')
        with patch.object(da, 'linked', side_effect=lambda p: p == self.root/'linked'):
            with self.assertRaises(ValueError): self.archive.restore(self.root/'linked/restore')

    def test_archive_does_not_archive_itself_or_caches(self):
        cache = self.model.parent/'tool_cache'
        cache.mkdir(); (cache/'scratch.blend').write_bytes(b'cache')
        (self.model.parent/'compiler.exe').write_bytes(b'build')
        self.archive.snapshot()
        _, inventory = self.archive.inventory()
        self.assertEqual(set(inventory), {self.rel})

    def test_git_control_file_bytes_preserved_without_hiding_sources(self):
        (self.root/'.gitignore').write_text('out/\n', encoding='utf8')
        self.archive.snapshot()
        self.assertFalse((self.archive.store/'files/.gitignore').exists())
        self.assertEqual((self.archive.store/'files/.gitignore.source').read_text(), 'out/\n')
        self.archive.restore(self.root/'restore_git', prefix='.gitignore')
        self.assertEqual((self.root/'restore_git/.gitignore').read_text(), 'out/\n')

    def test_disk_space_lock_and_unknown_topic(self):
        with patch.object(da.shutil, 'disk_usage', return_value=type('Disk', (), {'free': 0})()):
            with self.assertRaises(RuntimeError): self.archive.snapshot()
        with self.archive.lock():
            with self.assertRaises(RuntimeError): self.archive.snapshot()
        with self.assertRaises(ValueError): self.archive.snapshot(topic='unknown')
        self.assertFalse((self.archive.store/'LATEST.json').exists())

    def test_new_editable_topic_is_discovered(self):
        extra = self.root/'out/new_art/model.blend'
        extra.parent.mkdir(parents=True); extra.write_bytes(b'art')
        self.archive.snapshot(topic='new_art')
        records = self.archive.latest()[1]
        self.assertIn('out/new_art/model.blend', records)
        self.assertNotIn(self.rel, records)

    def narrow_selection(self):
        self.archive.config['sources'] = [dict(path='out/ships', topic='ships', include=[self.rel])]
        self.archive.config['discover_editable_out_topics'] = False
        da.atomic_json(self.archive.store/'archive_config.json', self.archive.config)

    def test_retention_preserves_concepts_and_all_markdown_history(self):
        concept = self.root/'out/ships/concepts/round_01/art.png'
        concept.parent.mkdir(parents=True); concept.write_bytes(b'concept v1')
        note = self.model.with_name('rejected_lesson.md'); note.write_text('first lesson')
        rejected = self.model.with_name('rejected.blend'); rejected.write_bytes(b'rejected shape')
        first = self.archive.snapshot()
        concept.write_bytes(b'concept v2'); note.write_text('corrected lesson')
        self.model.write_bytes(b'latest installed')
        self.archive.snapshot()
        self.narrow_selection()
        plan_path = self.root/'plan.json'
        plan = self.archive.compact_plan(plan_path)
        self.assertGreater(plan['remove_bytes'], 0)
        self.archive.compact_apply(plan_path)
        self.archive.verify(True)
        self.archive.restore(self.root/'latest')
        self.assertEqual((self.root/'latest'/self.rel).read_bytes(), b'latest installed')
        self.assertFalse((self.root/'latest/out/ships/rejected.blend').exists())
        self.archive.restore(self.root/'historic_notes', snapshot=first['manifest'])
        self.assertEqual((self.root/'historic_notes/out/ships/rejected_lesson.md').read_text(), 'first lesson')
        self.assertEqual((self.root/'historic_notes/out/ships/concepts/round_01/art.png').read_bytes(), b'concept v1')
        self.assertFalse(self.archive.history_path(__import__('hashlib').sha256(b'original authoring scene').hexdigest()).exists())
        self.assertEqual(rejected.read_bytes(), b'rejected shape')  # Original work is never deleted.
        self.assertEqual(note.read_text(), 'corrected lesson')

    def test_retention_rejects_stale_plan_and_changed_sources(self):
        self.archive.snapshot(); self.narrow_selection()
        plan = self.root/'plan.json'; self.archive.compact_plan(plan)
        self.model.write_bytes(b'new user edit')
        with self.assertRaises(RuntimeError): self.archive.compact_apply(plan)
        self.archive.snapshot()
        with self.assertRaises(RuntimeError): self.archive.compact_apply(plan)
        self.archive.compact_plan(plan)
        self.archive.config['sources'].append(dict(path='tools',topic='shared'))
        da.atomic_json(self.archive.store/'archive_config.json', self.archive.config)
        with self.assertRaises(RuntimeError): self.archive.compact_apply(plan)

    def test_source_only_policy_removes_game_copies_even_in_permanent_references(self):
        reference = self.root/'out/ships/references'
        reference.mkdir()
        outputs = [reference/'native.cmp', reference/'body.dfm', reference/'model.blend1']
        for p in outputs: p.write_bytes(b'compiled game output')
        concept = reference/'art.png'; concept.write_bytes(b'concept')
        data = reference/'hardpoints.json'; data.write_text('{"Position": [1,2,3]}')
        notes = reference/'backups/lessons.md'; notes.parent.mkdir(); notes.write_text('Keep experience')
        self.archive.config['sources'][0]['permanent'] = True
        self.archive.snapshot()
        self.archive.config['source_only_excluded_patterns'] = ['*.cmp', '*.dfm', '*.blend1', '*/backups/*']
        da.atomic_json(self.archive.store/'archive_config.json', self.archive.config)
        inventory = self.archive.inventory()[1]
        for p in outputs:
            rel = p.relative_to(self.root).as_posix()
            self.assertNotIn(rel, inventory)
            self.assertFalse(self.archive.selected(rel))
            self.assertFalse(self.archive.permanent_history(rel))
        plan = self.root/'plan.json'; self.archive.compact_plan(plan); self.archive.compact_apply(plan)
        self.archive.verify(True)
        for p in outputs:
            self.assertTrue(p.exists())
            self.assertFalse(self.archive.current_path(p.relative_to(self.root).as_posix()).exists())
        for p in (self.model, concept, data, notes):
            self.assertEqual(self.archive.current_path(p.relative_to(self.root).as_posix()).read_bytes(), p.read_bytes())

    def test_retention_tampering_cannot_remove_retained_payload(self):
        self.archive.snapshot(); self.narrow_selection()
        plan_path = self.root/'plan.json'; plan = self.archive.compact_plan(plan_path)
        payload = self.archive.current_path(self.rel)
        plan['remove'][payload.relative_to(self.archive.store).as_posix()] = dict(sha256=da.digest(payload),bytes=payload.stat().st_size)
        da.atomic_json(plan_path,plan)
        with self.assertRaises(RuntimeError): self.archive.compact_apply(plan_path)
        self.archive.verify(True)

    def test_retention_deletion_can_resume_after_interruption(self):
        obsolete = self.model.with_name('obsolete.blend'); obsolete.write_bytes(b'old')
        self.archive.snapshot(); self.narrow_selection()
        plan_path = self.root/'plan.json'; self.archive.compact_plan(plan_path)
        target = self.archive.current_path('out/ships/obsolete.blend')
        unlink = Path.unlink
        def fail_one(p, *args, **kwargs):
            if p == target: raise OSError('simulated deletion interruption')
            return unlink(p, *args, **kwargs)
        with patch.object(Path,'unlink',fail_one):
            with self.assertRaises(OSError): self.archive.compact_apply(plan_path)
        self.archive.verify(True)
        self.archive.compact_apply(plan_path)
        self.assertFalse(target.exists()); self.assertTrue(obsolete.exists())

    def test_recursive_filter_and_unregistered_new_topic(self):
        self.narrow_selection()
        entry = dict(path='out/ships', recursive=False)
        self.assertTrue(self.archive.matches(entry,self.rel))
        self.assertFalse(self.archive.matches(entry,'out/ships/sub/model.blend'))
        entry['exclude']=['*.blend']; self.assertFalse(self.archive.matches(entry,self.rel))
        new = self.root/'out/new/model.blend'; new.parent.mkdir(parents=True); new.write_bytes(b'new')
        with self.assertRaises(ValueError): self.archive.snapshot(topic='new')

    def test_scope_keeps_only_selected_source_and_preserves_relocated_experience(self):
        image = self.root/'out/ships/references/render.png'
        image.parent.mkdir(); image.write_bytes(b'reproducible render')
        notes = self.root/'out/ships/README.txt'; notes.write_text('experience')
        self.archive.snapshot()
        md = self.root/'assets/experience.md'; md.write_text(notes.read_text())
        self.archive.config['retention_scopes'] = [dict(path='out/ships',include=[self.rel],keep_notes=False)]
        da.atomic_json(self.archive.store/'archive_config.json',self.archive.config)
        self.archive=da.Archive(self.root)
        self.archive.snapshot()
        plan=self.root/'plan.json'; self.archive.compact_plan(plan); self.archive.compact_apply(plan)
        records=self.archive.latest()[1]
        self.assertIn(self.rel,records)
        self.assertIn('assets/experience.md',records)
        self.assertNotIn('out/ships/references/render.png',records)
        self.assertNotIn('out/ships/README.txt',records)
        self.assertTrue(image.exists()); self.assertTrue(notes.exists())

    def test_filter_is_not_reported_as_workspace_deletion(self):
        other = self.model.with_name('old.blend'); other.write_bytes(b'old scene')
        self.archive.snapshot(); self.narrow_selection(); self.archive.snapshot(fast=True)
        self.assertTrue(self.archive.latest()[1]['out/ships/old.blend']['workspace_present'])

    def test_global_whitelist_overrides_reference_history_without_losing_notes(self):
        cache = self.root/'out/ships/references/render.png'
        cache.parent.mkdir(); cache.write_bytes(b'recreatable')
        rejected = self.model.with_name('higa.blend'); rejected.write_bytes(b'rejected')
        art = self.root/'out/ships/concepts/unique.png'
        art.parent.mkdir(); art.write_bytes(b'unique concept')
        notes = self.root/'assets/experience.md'; notes.write_text('all experience')
        named_notes = self.model.with_name('model_README.txt'); named_notes.write_text('named journal')
        self.archive.snapshot()
        self.archive.config['source_whitelist'] = [self.rel,'out/ships/concepts/unique.png','*.md','*README.txt']
        da.atomic_json(self.archive.store/'archive_config.json',self.archive.config)
        self.archive=da.Archive(self.root)
        self.assertFalse(self.archive.permanent_history('out/ships/references/render.png'))
        self.assertTrue(self.archive.permanent_history('out/ships/model_README.txt'))
        self.archive.snapshot()
        plan=self.root/'plan.json'; self.archive.compact_plan(plan); self.archive.compact_apply(plan)
        records=self.archive.latest()[1]
        self.assertEqual(set(records),{self.rel,'out/ships/concepts/unique.png','assets/experience.md','out/ships/model_README.txt'})
        self.assertTrue(cache.exists()); self.assertTrue(rejected.exists())
        self.archive.verify(True)

    def test_blender_is_surrounded_by_checkpoints_even_on_job_failure(self):
        script = self.root/'tools/model.py'
        script.parent.mkdir(); script.write_text('# fixture', encoding='utf8')
        for code in (0, 3):
            order = []
            with patch.object(bw, 'ROOT', self.root), \
                 patch.object(bw, 'configure', return_value=self.root/'cache'), \
                 patch.object(da, 'Archive') as factory, \
                 patch.object(bw.subprocess, 'run') as run, \
                 patch.object(bw.sys, 'argv', ['blender_workspace.py', '--topic', 'ships', '--script', str(script)]):
                factory.return_value.snapshot.side_effect = lambda **kw: order.append(kw['label'])
                def execute(*args, **kwargs):
                    order.append('BLENDER')
                    return type('Result', (), {'returncode': code})()
                run.side_effect = execute
                self.assertEqual(bw.main(), code)
                self.assertEqual(order, ['Before Blender: tools/model.py', 'BLENDER',
                                         f'After Blender (exit {code}): tools/model.py'])
                factory.return_value.snapshot.side_effect = RuntimeError('archive unavailable')
                run.reset_mock()
                with self.assertRaises(RuntimeError): bw.main()
                run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
