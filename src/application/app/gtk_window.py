"""Run using the distribution's PyGObject and WebKitGTK, outside the private AI runtime."""
import os, sys, subprocess, re, time, threading, signal
from pathlib import Path
from startup import Transfer
from urllib.parse import urlsplit
import gi
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2, GLib

def present(window, url):
    if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}/#[\w-]{43}',url):raise ValueError("Invalid session")
    base=url.split('#')[0]
    view=WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
    def policy(view,decision,kind):
        if kind not in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):return False
        action=decision.get_navigation_action()
        uri=action.get_request().get_uri()
        if uri.split('#')[0]==base and kind==WebKit2.PolicyDecisionType.NAVIGATION_ACTION:return False
        decision.ignore()
        if action.is_user_gesture() and urlsplit(uri).scheme=='https':
            subprocess.Popen(['/usr/bin/xdg-open',uri],stdin=subprocess.DEVNULL)
        return True
    view.connect("decide-policy",policy)
    def permission(view,req):
        granted=False
        if isinstance(req,WebKit2.UserMediaPermissionRequest) and req.is_for_audio_device() and not req.is_for_video_device():
            dialog=Gtk.MessageDialog(transient_for=window,modal=True,message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.YES_NO,text="Allow BYOB to use your microphone for dictation?")
            granted=dialog.run()==Gtk.ResponseType.YES
            dialog.destroy()
        req.allow() if granted else req.deny()
        return True
    view.connect("permission-request",permission)
    def loaded(_, event):
        if event == WebKit2.LoadEvent.FINISHED:
            window.get_child().set_visible_child(view)
    view.connect('load-changed', loaded)
    window.get_child().add(view)
    view.show()
    view.load_uri(url)


def run():
    window = Gtk.Window(title="BYOB · Bring Your Own Brain")
    window.set_default_size(1040, 730)
    stack = Gtk.Stack()
    column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                     halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    spinner = Gtk.Spinner()
    spinner.set_size_request(36, 36)
    spinner.get_accessible().set_name('Loading BYOB')
    label = Gtk.Label()
    column.add(spinner)
    column.add(label)
    stack.add(column)
    window.add(stack)
    window.show_all()
    spinner.start()

    # Installed launchers show this very window before downloading Python.
    # Legacy local shortcuts already have a runtime and supply their URL on stdin.
    if len(sys.argv) == 1:
        present(window, sys.stdin.readline().strip())
        window.connect('destroy', lambda *_: Gtk.main_quit())
        GLib.io_add_watch(sys.stdin, GLib.IO_HUP | GLib.IO_ERR | GLib.IO_IN,
                          lambda *_: Gtk.main_quit())
        Gtk.main()
        return

    script, partial, total = sys.argv[1:]
    transfer = Transfer(int(total), time.monotonic())
    child = subprocess.Popen(['/bin/sh', script], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                             start_new_session=True, env=dict(os.environ, BYOB_GTK_HOST='1'))
    closing = ready = False

    def sample():
        if ready or closing:
            return False
        try:
            size = Path(partial).stat().st_size
        except OSError:
            size = 0
        label.set_text(transfer.estimate(size, time.monotonic()))
        return True

    def receive(url):
        nonlocal ready
        if not closing:
            ready = True
            label.set_text('')
            present(window, url)
        return False

    def close(*_):
        nonlocal closing
        closing = True
        window.hide()
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        return True

    def finished(status):
        if status and not closing:
            error = Gtk.MessageDialog(transient_for=window, modal=True,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                text="BYOB could not start. Check your connection and free space, then reopen BYOB.")
            error.run()
            error.destroy()
        Gtk.main_quit()
        return False

    def listen():
        for line in child.stdout:
            if line.startswith(b'BYOB-UI '):
                GLib.idle_add(receive, line[8:].decode('ascii').strip())
        GLib.idle_add(finished, child.wait())

    window.connect('delete-event', close)
    GLib.timeout_add(250, sample)
    threading.Thread(target=listen, daemon=True).start()
    Gtk.main()
    return 0 if closing else child.returncode


if __name__ == '__main__':
    sys.exit(run())
