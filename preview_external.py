"""Password-protected temporary HTTPS tunnel origin; not a production server."""
import base64,json,secrets,time
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from preview_phone import PhonePreviewHandler
from preview_server import ROOT,start_evidence_cleanup

SETTINGS=Path.home()/'.cache/tucson-bikes/external-preview.json'

class ExternalPreviewHandler(PhonePreviewHandler):
    expected_host='127.0.0.1:8002'
    @property
    def allowed_origins(self):
        return (json.loads(SETTINGS.read_text()).get('origin',''),)
    def permitted(self,method):
        config=json.loads(SETTINGS.read_text())
        if time.time()>config['expires_at']:
            self.send_error(503,'This preview has expired');return False
        expected='Basic '+base64.b64encode(('beta:'+config['password']).encode()).decode()
        if not secrets.compare_digest(self.headers.get('Authorization',''),expected):
            self.send_response(401);self.send_header('WWW-Authenticate','Basic realm="Tucson Bikes Beta", charset="UTF-8"');self.send_header('Content-Length','0');self.end_headers();return False
        return super().permitted(method)
    def end_headers(self):
        self.send_header('X-Robots-Tag','noindex, nofollow, noarchive')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        super().end_headers()

if __name__=='__main__':
    if not SETTINGS.exists():raise SystemExit('Create private preview settings before starting.')
    start_evidence_cleanup()
    with ThreadingHTTPServer(('127.0.0.1',8002),partial(ExternalPreviewHandler,directory=str(ROOT/'web'))) as server:
        print('Password-protected preview origin on loopback port8002',flush=True)
        server.serve_forever()
