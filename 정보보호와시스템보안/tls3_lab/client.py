import getpass
import os
from pathlib import Path
import socket
import ssl
from urllib.parse import urlencode

BASE = Path(__file__).resolve().parent
mode = os.environ.get('LAB_MODE', 'local')
body = urlencode({'id': input('ID: '), 'pwd': getpass.getpass('PWD: ')}).encode('ascii')
ctx = ssl.create_default_context(cafile=str(BASE / 'cert.pem'))
ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
ctx.set_alpn_protocols(['http/1.1'])
ctx.keylog_filename = str(BASE / f'{mode}.keys')
headers = ('POST /login HTTP/1.1\r\nHost: localhost\r\n'
           'Content-Type: application/x-www-form-urlencoded\r\n'
           f'Content-Length: {len(body)}\r\nConnection: close\r\n\r\n')
with socket.create_connection(('127.0.0.1', 8443), timeout=10) as tcp:
    with ctx.wrap_socket(tcp, server_hostname='localhost') as tls:
        print(tls.version(), tls.cipher()[0])
        tls.sendall(headers.encode('ascii') + body)
        chunks = []
        while data := tls.recv(65536):
            chunks.append(data)
        print(b''.join(chunks).decode('utf-8', 'replace'))
print('Key log:', ctx.keylog_filename)
