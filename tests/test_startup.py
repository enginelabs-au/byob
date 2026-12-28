"""Startup timing, platform launchers, and the optional Hermes handoff."""
import contextlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path('src/application/app').resolve()))
import core
import handoff
from startup import Transfer


class Loading(unittest.TestCase):
    def test_quick_download(self):
        speed = Transfer(1000, 0)
        self.assertEqual(speed.estimate(100, 0), '')
        self.assertEqual(speed.estimate(325, 1), '')  # Exactly 5 s projected
        self.assertEqual(speed.estimate(850, 2), '')

    def test_slow_resumed_download(self):
        speed = Transfer(1000, 0)
        self.assertEqual(speed.estimate(800, 1), '')
        self.assertEqual(speed.estimate(820, 2), 'About 10 s left')
        self.assertEqual(speed.estimate(840, 3), 'About 9 s left')
        self.assertEqual(speed.estimate(840, 5), '')  # stalled
        self.assertEqual(speed.estimate(10, 6), '')   # restarted
        self.assertEqual(speed.estimate(20, 7), 'About 2 min left')
        self.assertEqual(speed.estimate(1000, 8), '')

    def test_desktop_entry_points(self):
        for system in ('mac', 'windows', 'linux'):
            self.assertNotIn('Preparing your private workspace', Path('src', system).read_text())
        self.assertIn('Terminal=false', Path('stage.py').read_text())
        self.assertNotIn('open in your browser', Path('packaging/main.m').read_text())
        launcher = Path('packaging/launcher.c').read_text()
        for line in Path('src/windows').read_text().splitlines():
            if line.startswith('set "HASH='):
                self.assertIn(line[10:-1], launcher)


class Cancelled(Exception):
    pass


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        config = types.SimpleNamespace(is_managed=lambda: False)
        modules = patch.dict(sys.modules, {'hermes_cli.config': config})
        modules.start()
        self.addCleanup(modules.stop)
        self.setup = types.SimpleNamespace(_SetupCancelled=Cancelled,
            is_interactive_stdin=lambda: True, _setup_navigation_scope=contextlib.nullcontext,
            _run_setup_wizard_impl=Mock())

    def test_cancel_retry_then_reopen(self):
        action = self.setup._run_setup_wizard_impl
        action.side_effect = [Cancelled(), KeyboardInterrupt(), None]
        self.assertFalse(handoff.first_run(self.home, self.setup))
        self.assertFalse(handoff.first_run(self.home, self.setup))
        self.assertTrue(handoff.first_run(self.home, self.setup))
        self.assertTrue(handoff.first_run(self.home, self.setup))
        self.assertEqual(action.call_count, 3)
        self.assertTrue(action.call_args.args[0].quick)

    def test_error_does_not_complete_setup(self):
        self.setup._run_setup_wizard_impl.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            handoff.first_run(self.home, self.setup)
        self.assertFalse((self.home / '.byob-setup-complete').exists())

    def test_setup_required_before_external_launch(self):
        for ready, onboard, phase, installed in [(False, True, 'chat', True),
                (True, False, 'onboard', True), (True, True, 'chat', False)]:
            session = types.SimpleNamespace(done=ready, config={'onboard':onboard},
                                            phase=phase, features={'hermes':installed})
            with self.assertRaises(ValueError):
                core.Conversation.launch_hermes(session)
