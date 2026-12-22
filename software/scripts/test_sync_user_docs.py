import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('sync_user_docs', Path(__file__).with_name('sync_user_docs.py'))
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class UserDocsSyncTests(unittest.TestCase):
    def test_mirrors_nested_content_and_removes_stale_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target = Path(temporary)/'source', Path(temporary)/'target'
            source.mkdir()
            (source/'index.mdx').write_text('# DTT')
            (source/'img').mkdir()
            (source/'img/screen.webp').write_bytes(b'\x00\xffimage')
            target.mkdir()
            (target/'old.md').write_text('stale')
            MODULE.sync(source, target)
            self.assertEqual(MODULE.files(source), MODULE.files(target))
            self.assertFalse((target/'old.md').exists())

    def test_check_detects_drift_without_editing(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target = Path(temporary)/'source', Path(temporary)/'target'
            source.mkdir()
            target.mkdir()
            (source/'index.mdx').write_text('# DTT')
            (target/'index.mdx').write_text('edited copy')
            with self.assertRaises(ValueError):
                MODULE.sync(source, target, check=True)
            self.assertEqual((target/'index.mdx').read_text(), 'edited copy')

    def test_invalid_source_preserves_existing_docs(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target = Path(temporary)/'source', Path(temporary)/'target'
            source.mkdir()
            target.mkdir()
            (target/'index.mdx').write_text('# DTT')
            with self.assertRaises(ValueError):
                MODULE.sync(source, target)
            self.assertEqual((target/'index.mdx').read_text(), '# DTT')

    def refused_source(self, prepare):
        """Sync a source that prepare() spoils; docs must stay as they were."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, target = root/'source', root/'target'
            source.mkdir()
            target.mkdir()
            (source/'index.mdx').write_text('# DTT')
            (target/'index.mdx').write_text('# DTT')
            prepare(root, source)
            with self.assertRaises(ValueError) as refused:
                MODULE.sync(source, target)
            self.assertEqual(sorted(p.name for p in target.rglob('*')), ['index.mdx'])
            return str(refused.exception)

    def test_refuses_a_linked_file(self):
        def prepare(root, source):
            (root/'outside.txt').write_text('not documentation')
            (source/'notes.mdx').symlink_to(root/'outside.txt')
        self.assertIn('symbolic link', self.refused_source(prepare))

    def test_refuses_a_linked_directory(self):
        def prepare(root, source):
            (root/'outside').mkdir()
            (root/'outside/page.mdx').write_text('# Outside')
            (source/'guides').symlink_to(root/'outside', target_is_directory=True)
        self.assertIn('symbolic link', self.refused_source(prepare))

    def test_refuses_a_dangling_link(self):
        def prepare(root, source):
            (source/'gone.mdx').symlink_to(root/'missing.mdx')
        self.assertIn('symbolic link', self.refused_source(prepare))

    def test_refuses_unexpected_file_types(self):
        for name in ('run.sh', 'config', 'archive.zip', 'page.mdx.py'):
            with self.subTest(name=name):
                def prepare(root, source, name=name):
                    (source/name).write_text('x')
                self.assertIn('file type', self.refused_source(prepare))

    def test_refuses_oversized_files(self):
        def prepare(root, source):
            with (source/'huge.png').open('wb') as handle:
                handle.truncate(MODULE.MAX_FILE_BYTES + 1)
        self.assertIn('bytes', self.refused_source(prepare))

    def test_accepts_every_documentation_type(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, target = Path(temporary)/'source', Path(temporary)/'target'
            source.mkdir()
            target.mkdir()
            (source/'index.mdx').write_text('# DTT')
            for suffix in sorted(MODULE.ALLOWED_SUFFIXES):
                (source/f'file{suffix.upper()}').write_bytes(b'data')
            MODULE.sync(source, target)
            self.assertEqual(MODULE.files(source), MODULE.files(target))

    def test_committed_docs_pass_the_rules(self):
        docs = Path(__file__).resolve().parents[2]/'docs'
        self.assertIn(Path('index.mdx'), MODULE.files(docs))
