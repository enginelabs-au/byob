"""Run using the distribution's PyGObject and WebKitGTK, outside the private AI runtime."""
import sys, subprocess, re
from urllib.parse import urlsplit
import gi
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2, GLib

def run():
    url=sys.stdin.readline().strip()
    if not re.fullmatch(r'http://127\.0\.0\.1:\d{1,5}/#[\w-]{43}',url):raise ValueError("Invalid session")
    base=url.split('#')[0]
    window=Gtk.Window(title="BYOB · Bring Your Own Brain")
    window.set_default_size(1040,730)
    window.connect("destroy",lambda *_:Gtk.main_quit())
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
    def watch(*args):
        Gtk.main_quit()
        return False
    GLib.io_add_watch(sys.stdin,GLib.IO_HUP|GLib.IO_ERR|GLib.IO_IN,watch)
    window.add(view)
    window.show_all()
    view.load_uri(url)
    Gtk.main()
if __name__=='__main__':run()
