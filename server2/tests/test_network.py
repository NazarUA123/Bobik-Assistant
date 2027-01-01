"""Real HTTP sockets and upstream cancellation; LLM content is a test double."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import sys
import threading
import time

import httpx
from backend.tls import verified_context
import uvicorn

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend.schemas import initial_settings


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]


def test_real_http_sse_cancellation_and_history(tmp_path):
    closed = threading.Event()
    producing = threading.Event()
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            raw = json.dumps({'models':[{'name':'socket-test'}]}).encode()
            self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
            self.wfile.write(raw)
        def do_POST(self):
            self.rfile.read(int(self.headers.get('Content-Length','0')))
            self.send_response(200); self.send_header('Content-Type','application/x-ndjson'); self.end_headers()
            try:
                for _ in range(20):
                    self.wfile.write(b'{"message":{"content":"Respuesta parcial "}}\n')
                    self.wfile.flush()
                    producing.set()
                    time.sleep(0.1)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):
                closed.set()
    upstream = ThreadingHTTPServer(('127.0.0.1',0),Upstream)
    threading.Thread(target=upstream.serve_forever,daemon=True).start()
    port = free_port()
    app = create_app(tmp_path)
    server = uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error',access_log=False))
    thread = threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=5,verify=verified_context()) as client:
            for _ in range(100):
                if server.started: break
                time.sleep(0.03)
            assert server.started
            client.get('/api/session').raise_for_status()
            cfg = initial_settings()
            cfg['providers'][0].update(base_url=f'http://127.0.0.1:{upstream.server_port}',model='socket-test')
            client.put('/api/settings',json=cfg).raise_for_status()
            terminal = None
            cid = None
            cancellation_sent = False
            deltas = []
            with client.stream('POST','/api/chat',json={'message':'socket test'}) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.startswith('data: '): continue
                    event = json.loads(line[6:])
                    cid = event['conversation_id']
                    if event['type'] == 'delta':
                        deltas.append(event['text'])
                    if event['type'] == 'start' and not cancellation_sent:
                        # Stop an actual upstream response while its draft is
                        # still held back for language validation.
                        assert producing.wait(3)
                        cancellation_sent = True
                        cancel = client.post('/api/chat/requests/'+event['request_id']+'/cancel',json={})
                        assert cancel.json()['cancelled']
                    if event['type'] in ('done','cancelled','error'):
                        terminal = event['type']
            assert terminal == 'cancelled'
            assert cancellation_sent
            assert deltas == []
            assert closed.wait(3),'La conexión HTTP del proveedor debe cerrarse al cancelar'
            rows = client.get('/api/chat/history',params={'conversation_id':cid}).json()
            assert rows[-1]['content'] == ''
            assert rows[-1]['status'] == 'cancelled'
            # Reload / reconnect uses persisted rows instead of resubmitting a turn.
            assert client.get('/api/chat/history').json()[0]['id'] == cid
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        upstream.shutdown()
        upstream.server_close()
