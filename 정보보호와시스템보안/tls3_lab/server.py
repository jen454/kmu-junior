"""수업용 ID/PWD 로그인. 127.0.0.1에만 바인딩, 서비스 배포용 코드 아님."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import ssl
from urllib.parse import parse_qs

BASE = Path(__file__).resolve().parent

class LoginHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def reply(self, status, body, content_type='text/plain; charset=utf-8'):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True
    def do_GET(self):
        if self.path != '/':
            return self.reply(404, b'Not found\n')
        self.reply(200, b'<form method="post" action="/login">'
                   b'<input name="id" placeholder="ID">'
                   b'<input name="pwd" type="password" placeholder="PWD">'
                   b'<button>Login</button></form>', 'text/html; charset=utf-8')
    def do_POST(self):
        if self.path != '/login':
            return self.reply(404, b'Not found\n')
        try:
            size = int(self.headers.get('Content-Length', '-1'))
            if not 0 <= size <= 4096:
                return self.reply(413, b'Invalid body length\n')
            form = parse_qs(self.rfile.read(size).decode('utf-8'), keep_blank_values=True)
        except (ValueError, UnicodeError):
            return self.reply(400, b'Bad request\n')
        good_id = hmac.compare_digest(form.get('id', [''])[0].encode(), b'student')
        good_pwd = hmac.compare_digest(form.get('pwd', [''])[0].encode(), b'pass1234')
        ok = good_id and good_pwd
        self.reply(200 if ok else 401, b'Hello World!\n' if ok else b'Login failed.\n')

if __name__ == '__main__':
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(BASE / 'cert.pem', BASE / 'key.pem')
    ctx.set_alpn_protocols(['http/1.1'])
    server = ThreadingHTTPServer(('127.0.0.1', 8443), LoginHandler)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    print('TLS 1.3 server: https://localhost:8443 | Ctrl+C to stop', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
