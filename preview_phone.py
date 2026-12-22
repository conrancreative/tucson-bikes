"""Temporary private-Wi-Fi routes preview. Local development only."""
import argparse
import re
from functools import partial
from http.server import ThreadingHTTPServer
from ipaddress import IPv4Address, ip_network
from urllib.parse import urlsplit
from preview_server import PreviewHandler, ROOT, start_evidence_cleanup

ASSETS={'/routes/','/routes/index.html','/routes/methodology/','/routes/methodology/index.html',
        '/routes/methodology/methodology.js','/styles.css','/shared/common.js',
        '/route-planner.js','/product-usage.js','/analytics-config.js','/product-feedback.js','/feedback-questions.json','/bike-routes.js','/quiet-basemap.js'}
READ_APIS={'/api/bike-routes','/api/route-methodology'}
WRITE_APIS={'/api/plan-route','/api/product-feedback','/api/product-events'}

class PhonePreviewHandler(PreviewHandler):
    expected_host=None
    def permitted(self,method):
        if self.headers.get('Host')!=self.expected_host:
            self.send_error(403);return False
        endpoint=urlsplit(self.path).path
        allowed=WRITE_APIS if method=='POST' else ASSETS|READ_APIS|{'/'}
        if method=='POST' and endpoint=='/route':return True
        if method!='POST' and re.fullmatch(r'/assets/[\w.-]+\.(js|css|woff2)',endpoint):return True
        if endpoint not in allowed:
            self.send_error(404);return False
        if endpoint=='/api/route-methodology' and urlsplit(self.path).query:
            self.send_error(404);return False
        return True
    def do_GET(self):
        if not self.permitted('GET'):return
        if urlsplit(self.path).path=='/':
            self.send_response(302);self.send_header('Location','/routes/');self.end_headers();return
        super().do_GET()
    def do_HEAD(self):
        if self.permitted('HEAD'):super().do_HEAD()
    def do_POST(self):
        if not self.permitted('POST'):return
        if self.headers.get('Origin') not in self.allowed_origins:
            self.send_error(403);return
        super().do_POST()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',required=True,help='The Mac private Wi-Fi IPv4 address')
    parser.add_argument('--port',type=int,default=8001)
    args=parser.parse_args()
    address=IPv4Address(args.host)
    if not (address in ip_network('10.0.0.0/8') or address in ip_network('172.16.0.0/12') or address in ip_network('192.168.0.0/16')):
        parser.error('Use a private Wi-Fi address, not a public or wildcard address.')
    PhonePreviewHandler.expected_host=f'{address}:{args.port}'
    PhonePreviewHandler.allowed_origins=(f'http://{address}:{args.port}',)
    start_evidence_cleanup()
    handler=partial(PhonePreviewHandler,directory=str(ROOT/'dist'))
    with ThreadingHTTPServer((str(address),args.port),handler) as server:
        print(f'Phone preview: http://{address}:{args.port}/routes/ (Ctrl+C to stop)',flush=True)
        server.serve_forever()

if __name__=='__main__':main()
