"""Local-only BYOB Digital UI."""
from service import *
class Web(Handler):
    def do_POST(self):
        b=self.server.brain;url=self.path
        if not self.allowed(url.startswith('/v1/')):return self.send({'error':'Reopen BYOB to reconnect.'},403)
        try:
            n=int(self.headers.get('Content-Length','-1'));require(0<=n<=12_000_000,'Message too large')
            body=self.rfile.read(n)
            x=json.loads(body or b'{}') if url!='/audio' else {}
            require(isinstance(x,dict),'Invalid request.')
            if url=='/desktop-ready':
                if os.getenv('BYOB_UI_TEST')=='1':save(ROOT/'ui-ready.json',dict(version=VERSION,platform=OS))
                return self.send({'ok':True})
            if url=='/quit':
                self.send({'ok':True});threading.Thread(target=pidquit,args=[b],daemon=True).start();return
            if url=='/start':b.setup(x)
            elif url=='/manage':b.control(x)
            elif url=='/folder':return self.send(dict(folder=folderpicker()))
            elif url=='/verify-all':b.verify_all()
            elif url=='/scan':b.start_scan(True)
            elif url=='/notice':b.notice(x)
            elif url=='/upgrade':b.upgrades(x)
            elif url=='/preferences' and not b.done:
                with b.lock:return self.send(b.preferences(x))
            elif url=='/open-folder':
                require(b.phase=='chat','Finish BYOB setup first.')
                p=str(ROOT)
                if WIN:os.startfile(p)
                elif MAC:subprocess.Popen(['/usr/bin/open',p])
                else:subprocess.Popen(['/usr/bin/xdg-open',p])
            else:
                require(b.busy.acquire(False),'Finishing another task. Try again in a moment.')
                b.working=True
                try:
                    if url=='/guide':return self.send({'text':b.guide(x['text'])})
                    if url=='/chat':return self.send(b.chat(x))
                    if url=='/audio':return self.send({'text':b.transcribe(body)})
                    if url=='/preferences':return self.send(b.preferences(x))
                    if url=='/index':b.index(x.get('folder',''))
                    elif url=='/jev' and b.done:
                        k=x.get('key','')
                        require(not k or (x.get('confirm') is True and re.fullmatch(r'[!-~]{6,4096}',k)),'Consent and a valid API key are required.')
                        b.cloud=k or None
                    elif url=='/feedback':b.feedback(x)
                    elif url=='/hermes':b.launch_hermes()
                    elif url=='/v1/chat/completions':return b.bridge(self,x)
                    else:return self.send({},404)
                finally:b.working=False;b.busy.release()
            self.send({'ok':True})
        except (ConnectionResetError,BrokenPipeError):pass
        except Exception as e:self.send({'error':error_text(e)},400)
def desktop(b,url):
    if WIN:
        from windows_window import run
        run(url,b.stopping)
    else:
        with subprocess.Popen(['/usr/bin/python3','-I','-B',str(APP/'gtk_window.py')],stdin=subprocess.PIPE) as ui:
            ui.stdin.write((url+'\n').encode('ascii'));ui.stdin.flush()
            while ui.poll() is None and not b.stopping.wait(.25):pass
            ui.stdin.close()
            if ui.wait(timeout=15):raise RuntimeError('Could not open the WebKitGTK desktop window.')
def serve():
    os.umask(0o077)
    if '--daily' in sys.argv:
        daily_only();return
    handle=lockfile(ROOT/'session.lock')
    fp=ROOT/'running.json'
    if not handle:
        for i in range(15):
            try:
                run=load_json(fp,{})
                if local(run['port'],run['key'],'/state',timeout=2):
                    print('BYOB is already running. Return to the BYOB window.')
                    return
            except Exception:pass
            time.sleep(.35)
        print('BYOB is already open. Return to your existing window.');return
    with handle:
        b=Digital()
        server=ThreadingHTTPServer(('127.0.0.1',0),Web);server.brain=b;b.http=server
        for sig in [signal.SIGTERM]+([signal.SIGHUP] if hasattr(signal,'SIGHUP') else []):
            signal.signal(sig,lambda *_:threading.Thread(target=pidquit,args=[b],daemon=True).start())
        url='http://127.0.0.1:'+str(server.server_port)+'/#'+TOKEN
        save(fp,dict(port=server.server_port,key=TOKEN))
        print(TITLE+' is running locally.',flush=True)
        b.begin()
        try:
            if os.getenv('BYOB_NO_BROWSER') or MAC or (OS=='linux' and os.getenv('BYOB_GTK_HOST')=='1'):
                if not os.getenv('BYOB_NO_BROWSER'):
                    require(not MAC or os.getenv('BYOB_APP_WINDOW')=='1','Open BYOB from Applications.')
                    print('BYOB-UI '+url,flush=True)
                server.serve_forever(.25)
            else:
                loop=threading.Thread(target=server.serve_forever,args=(.25,),daemon=True)
                loop.start()
                try:desktop(b,url)
                finally:
                    server.shutdown()
                    loop.join()
        except KeyboardInterrupt:pass
        finally:b.shutdown();server.server_close();fp.unlink(missing_ok=True)
if __name__=='__main__':serve()
