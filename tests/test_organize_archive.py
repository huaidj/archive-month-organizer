import json
import subprocess
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'organize_archive.py'


class OrganizerTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / 'input'
        self.source.mkdir()
        self.output = self.root / 'output'

    def run_tool(self, *args):
        return subprocess.run([sys.executable, '-B', str(SCRIPT), str(self.source), str(self.output), *args],
                              capture_output=True, text=True, encoding='utf-8')

    def sample(self):
        page = EmailMessage()
        page.set_content('<em id="publish_time">2024年3月14日 16:27</em>', subtype='html',
                         charset='utf-8', cte='quoted-printable')
        return {
            'page.mhtml': page.as_bytes(),
            'page.pdf': b'%PDF-1.4 synthetic fixture',
            'page.url.txt': b'https://example.invalid/article',
            'fallback.mht': b'<p>2024-03-14 appears outside the marker.</p>',
            'iso.mht': b'<em class="publish_time">2025-12-01T03:00:00</em>',
            'orphan.pdf': b'%PDF-1.4 orphan',
        }

    def seed(self):
        sample = self.sample()
        for name, raw in sample.items():
            (self.source / name).write_bytes(raw)
        return sample

    def test_preview_is_read_only(self):
        source_bytes = self.seed()
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report['copied'])
        self.assertEqual((report['archives'], report['files']), (3, 5))
        self.assertFalse(self.output.exists())
        self.assertEqual({f.name: f.read_bytes() for f in self.source.iterdir()}, source_bytes)

    def test_apply_preserves_bytes_and_adds_index(self):
        source_bytes = self.seed()
        result = self.run_tool('--apply')
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report['copied'])
        self.assertEqual(report, json.loads((self.output / 'index.json').read_text(encoding='utf-8')))
        locations = {item['source']: item['destination'] for item in report['operations']}
        self.assertEqual(locations['page.mhtml'], '2024-03/page.mhtml')
        self.assertEqual(locations['iso.mht'], '2025-12/iso.mht')
        self.assertEqual(locations['fallback.mht'], 'unknown-date/fallback.mht')
        self.assertNotIn('orphan.pdf', locations)
        for name, relative in locations.items():
            self.assertEqual((self.output / relative).read_bytes(), source_bytes[name])
        self.assertEqual({f.name: f.read_bytes() for f in self.source.iterdir()}, source_bytes)

    def test_existing_destination_is_preserved(self):
        self.seed()
        self.output.mkdir()
        marker = self.output / 'index.json'
        marker.write_bytes(b'keep me')
        result = self.run_tool('--apply')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(marker.read_bytes(), b'keep me')

    def test_ambiguous_archive_is_rejected_before_writes(self):
        self.seed()
        (self.source / 'page.mht').write_bytes(b'duplicate stem')
        result = self.run_tool('--apply')
        self.assertEqual(result.returncode, 1)
        self.assertIn('Ambiguous archive stem', result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
