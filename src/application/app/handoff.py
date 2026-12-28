"""Keep BYOB's local connection separate from choices made in Hermes."""
from argparse import Namespace
import os
import re
import tempfile


def refresh_config(home, bridge):
    # Only needed in the installed Hermes environment, which provides its own YAML adapter.
    import hermes_yaml as yaml
    path = home / 'config.yaml'
    config = yaml.safe_load(path.read_text(encoding='utf8'))
    model = config.get('model')
    changed = False
    if isinstance(model, dict) and model.get('provider') == 'custom' and model.get('default') == 'byob':
        # Upgrade the ephemeral port stored by earlier BYOB builds.
        if re.fullmatch(r'http://127\.0\.0\.1:\d+/v1', str(model.get('base_url'))):
            model['base_url'] = '${OPENAI_BASE_URL}'
            changed = True
        if model.get('base_url') == '${OPENAI_BASE_URL}' and model.get('context_length') != bridge['context']:
            model['context_length'] = bridge['context']
            changed = True
        if model.get('api_key') == bridge['token']:
            model['api_key'] = '${OPENAI_API_KEY}'
            changed = True
    servers = config.get('mcp_servers') or {}
    qmd = servers.get('qmd') or {}
    # Only manage BYOB's QMD entry, leaving other servers alone.
    if not qmd or 'QMD_CONFIG_DIR' in qmd.get('env', {}):
        if bridge.get('qmd') and bridge['qmd'] != qmd:
            servers['qmd'] = bridge['qmd']
            config['mcp_servers'] = servers
            changed = True
        elif qmd and not bridge.get('qmd'):
            servers.pop('qmd')
            changed = True
    if changed:
        with tempfile.NamedTemporaryFile(mode='w', dir=home, encoding='utf8', delete=False) as f:
            yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)
        os.replace(f.name, path)


def first_run(home, setup):
    marker = home / '.byob-setup-complete'
    if marker.is_file():
        return True
    from hermes_cli.config import is_managed
    if not setup.is_interactive_stdin() or is_managed():
        raise SystemExit('Hermes needs an interactive terminal to finish setup.')
    # The pinned Hermes version's public wrapper returns None on both Escape
    # and success. Use its navigation scope so Escape never starts chat.
    try:
        with setup._setup_navigation_scope():
            setup._run_setup_wizard_impl(Namespace(quick=True))
    except (setup._SetupCancelled, KeyboardInterrupt, EOFError):
        print('Hermes setup paused. Open Hermes from BYOB to resume.')
        return False
    marker.touch(mode=0o600)
    return True


def renew_gateway(home, source, session):
    """An idle BYOB gateway retains its parent's old loopback address and token."""
    import json
    import time
    from pathlib import Path
    from gateway.status import live_gateway_pid_for_home
    from hermes_cli.gateway import stop_profile_gateway

    stamp = home / '.byob-session'
    if stamp.is_file() and stamp.read_text() == session:
        return
    pid = live_gateway_pid_for_home(home)
    if pid:
        record = json.loads((home / 'gateway.pid').read_text(encoding='utf8'))
        args = record.get('argv', [])
        # Never manage an independently installed or persistent Hermes gateway.
        if (record.get('pid') != pid or '--idle-exit' not in args or
                Path(args[0]).resolve() != (Path(source) / 'hermes_cli/main.py').resolve()):
            raise SystemExit('Close the previous BYOB Hermes session and try again.')
        stop_profile_gateway(expected_pid=pid)
        for _ in range(100):
            if not live_gateway_pid_for_home(home):
                break
            time.sleep(.1)
        else:
            raise SystemExit('The previous Hermes session is still closing. Try again soon.')
    stamp.write_text(session, encoding='utf8')
