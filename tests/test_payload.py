"""Recreate the application archive in memory and check the matching package inventory."""
from pathlib import Path
from unittest import TestCase
import hashlib
import io
import zipfile


class Application(TestCase):
    def test_application_in_every_installer(self):
        root = Path('src/application')
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            for file in sorted(root.rglob('*')):
                if file.is_file() and file.suffix in {'.py', '.json', '.js', '.css', '.html', '.webp', '.txt'}:
                    name = file.relative_to(root).as_posix()
                    archive.writestr(zipfile.ZipInfo(name), file.read_bytes(), zipfile.ZIP_DEFLATED, 9)
        digest = hashlib.sha256(buffer.getvalue()).hexdigest()
        version = Path('VERSION').read_text().strip()
        inventory = Path('docs/contents.md').read_text(encoding='utf-8').splitlines()
        packages = {}
        for line in inventory:
            if line.startswith('## '):
                name, release = line[3:].rsplit(' ', 1)
            elif 'byob.pyz` |' in line:
                packages[name] = (release, line)
        self.assertEqual(set(packages), {'macOS', 'Windows', 'Debian and Ubuntu', 'Fedora'})
        for name, (release, line) in packages.items():
            if name == 'Windows' and release == '1.3.0':
                # Windows still ships the previous signed release.
                self.assertIn('3f81476f228dad0ded6a84cafd4b1a280d28ffdebc31dfcb86b39b536b404d1f', line)
            else:
                self.assertEqual(release, version)
                self.assertIn(digest, line)
