"""Real local HTTP test harness, not a production backend."""
from pathlib import Path
from tempfile import TemporaryDirectory
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import threading
import sys
from protocol.strict import sha256
from core.build import build,build_view,finish_release
from core.storage import Store,ContentWriter
from core.publish import publish
from core.interop import refresh
from fixtures.synthetic import make
from core.effective import compile_view

class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin","*");self.send_header("Cache-Control","no-store")
        super().end_headers()
    def log_message(self,*args):pass

def prepare(path,instance,amount,version):
    s,p=make(instance,amount,version)
    build(".",None,path,source=s,plans=p,provenance={"knowledge_commit":"synthetic","manifest_hash":sha256(b"synthetic"),"code_commit":"synthetic"})

def main():
    with TemporaryDirectory() as tmp:
        base=Path(tmp);roots=[];servers=[];threads=[]
        for instance,amount,version in [("synthetic-a","4","2.0"),("synthetic-b","6","3.0")]:
            stage=base/("stage-"+instance);root=base/instance;prepare(stage,instance,amount,version)
            publish(stage,root,base/("archive-"+instance));roots.append(root)
            server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=root))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();servers.append(server);threads.append(thread)
        urls=["http://127.0.0.1:"+str(s.server_port)+"/mpkb.json" for s in servers]
        refresh(roots[0],[{"instance_id":"synthetic-b","endpoint":urls[1]}],allow_loopback=True)
        # Child runs Node tests while the two static origins are serving.
        import subprocess
        try:return subprocess.call(["node","tests/m2/test_read.mjs",*urls])
        finally:
            for server in servers:server.shutdown();server.server_close()
            for thread in threads:thread.join()
if __name__=="__main__":raise SystemExit(main())
