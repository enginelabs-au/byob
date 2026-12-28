"""Recreate the application archive in memory and check the published digest."""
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
        inventory = Path('docs/contents.md').read_text(encoding='utf-8').splitlines()
        packages = [line for line in inventory if 'byob.pyz` |' in line]
        self.assertEqual(len(packages), 4)
        for package in packages:
            self.assertIn(digest, package)
