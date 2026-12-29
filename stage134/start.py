"""Launch the local browser demo. Only the optional PC kit needs third-party Python packages."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import io
import json
import webbrowser
import zipfile

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'demo'


def pc_kit():
    # Reuse the bundled web assets instead of shipping a second copy.
    out = io.BytesIO()
    manifest = json.loads((ROOT / 'kit.json').read_text(encoding='utf8'))
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as kit:
        for name in manifest:
            file = WEB / name[3:] if name.startswith('ui/') else ROOT / 'kit' / name
            kit.write(file, name)
    return out.getvalue()


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript',
                      '.wasm': 'application/wasm', '.gz': 'application/octet-stream'}

    def list_directory(self):
        self.send_error(404)

    def do_GET(self):
        if self.headers.get('Host') != '127.0.0.1:' + str(self.server.server_port):
            return self.send_error(403)
        if self.path == '/ai/credit-local.zip':
            data = pc_kit()
            self.send_response(200)
            self.send_header('Content-Type', 'application/zip')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        return super().do_GET()

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(WEB))) as http:
        url = 'http://127.0.0.1:%d/' % http.server_port
        print(url, flush=True)
        print('Stop with Ctrl+C', flush=True)
        webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
