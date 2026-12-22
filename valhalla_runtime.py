"""Supervise the loopback-only daemon and serve the local or beta API."""
import json
from pathlib import Path
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from valhalla_router import route


class LocalHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/status':
            return self.send_error(404)
        try:
            with urlopen('http://127.0.0.1:8003/status', timeout=1) as response:
                self.reply(200, {**json.load(response), 'graph_version': Path('/data/graph_version').read_text().strip()})
        except OSError:
            self.send_error(503)

    def do_POST(self):
        if self.path != '/route':
            return self.send_error(404)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                return self.send_error(413)
            self.reply(200, route(json.loads(self.rfile.read(size))))
        except ValueError as error:
            self.reply(400, {'error': str(error)})
        except OSError:
            self.send_error(503)


def main():
    config = json.load(open('/data/service.json'))
    config['httpd']['service']['listen'] = 'tcp://127.0.0.1:8003'
    with open('/tmp/service.json', 'w') as target:
        json.dump(config, target)
    process = subprocess.Popen(['valhalla_service', '/tmp/service.json', '2'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError('Valhalla exited during startup')
            try:
                urlopen('http://127.0.0.1:8003/status', timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError('Valhalla startup timed out')
        if '--local' in sys.argv:
            with ThreadingHTTPServer(('0.0.0.0', 8002), LocalHandler) as server:
                server.serve_forever()
        else:
            import beta_server
            beta_server.main()
    finally:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


if __name__ == '__main__':
    main()
