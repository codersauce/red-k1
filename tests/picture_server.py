"""Serve fixture bytes on a random loopback port, with no outside resources."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
import tempfile
from threading import Event, Thread

PNG = (Path(__file__).resolve().parents[1] / "packaging/icons/red-k1-16.png").read_bytes()
LIMIT = 8 * 1024 * 1024
# Red ee5bda74, src/editor/markdown_images.rs. The CRCs are valid,
# but the palette ends after just two channels of the second color.
CUT_PALETTE = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000400000004008030000009db781ec000000"
    "05504c5445ff000000ff8500fc000000000374524e53000000fa76c4de0000001b494441"
    "5478daedc18100000000c3a0f953dfe00455010000007c0310400001bd3cb78f00000000"
    "49454e44ae426082"
)


class Loopback(ThreadingHTTPServer):
    request_queue_size = 128


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append(self.path)
        path = self.path
        if path == "/hold-cancel":
            self.server.started.set()
            self.connection.settimeout(7)
            try:
                if self.connection.recv(1) == b"":
                    self.server.cancelled.set()
            except ConnectionResetError:
                self.server.cancelled.set()
            except TimeoutError:
                pass
            return
        if path.startswith("/hold"):
            self.server.started.set()
            self.server.release.wait(12)
        if path == "/disconnect":
            return
        status, data = 200, self.server.image
        redirect = None
        if path == "/corrupt":
            data = b"no"
        elif path == "/redirect":
            status, redirect = 302, "/pixel"
        elif path == "/local-file":
            status, redirect = 302, self.server.local_file
        elif path == "/loop":
            status, redirect = 302, "/loop"
        elif path.startswith("/status/"):
            status, data = int(path.split("/")[-1]), b""
        elif path == "/oversize":
            data = b"x" * (LIMIT + 1)
        elif path == "/large-stream":
            data = b""
        self.send_response(status)
        if redirect:
            self.send_header("Location", redirect)
        self.send_header("Content-Type", "image/png")
        self.send_header("Connection", "close")
        if path == "/large-stream":
            self.send_header("Transfer-Encoding", "chunked")
        else:
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            if path == "/large-stream":
                block = b"10000\r\n" + b"x" * 65536 + b"\r\n"
                for _ in range(LIMIT // 65536 + 1):
                    self.wfile.write(block)
                self.wfile.write(b"0\r\n\r\n")
            else:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass


def credentials(root):
    # Only the isolated editor receives the public certificate. The private
    # keys and certificate store disappear with the temporary directory.
    ca = root / "root.pem"
    key = root / "root.key"
    csr = root / "loopback.csr"
    leaf = root / "loopback.pem"
    private = root / "loopback.key"
    conf = root / "loopback.conf"
    conf.write_text("""[req]
prompt=no
distinguished_name=dn
[dn]
CN=Local Markdown fixture
[root]
basicConstraints=critical,CA:TRUE
subjectKeyIdentifier=hash
keyUsage=critical,keyCertSign,cRLSign
[leaf]
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=IP:127.0.0.1,DNS:localhost
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid
""")

    def run(*args):
        subprocess.run(["openssl", *args], cwd=root, check=True, capture_output=True)

    args = ["req", "-new", "-sha256", "-newkey", "rsa:2048", "-nodes", "-config", conf]
    run(*args, "-x509", "-extensions", "root", "-keyout", key, "-out", ca, "-days", "2")
    run(*args, "-subj", "/CN=localhost", "-keyout", private, "-out", csr)
    run("x509", "-req", "-sha256", "-extensions", "leaf", "-extfile", conf, "-in", csr,
        "-out", leaf, "-days", "1", "-CA", ca, "-CAkey", key, "-set_serial", "2")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(leaf, private)
    return context, ca


@contextmanager
def pictures(tls=False):
    with tempfile.TemporaryDirectory(prefix="rk-pictures-") as tmp:
        root = Path(tmp)
        asset = root / "outside.png"
        asset.write_bytes(PNG)
        with Loopback(("127.0.0.1", 0), Handler) as server:
            server.image = PNG
            server.requests = []
            server.local_file = asset.as_uri()
            server.release = Event()
            server.cancelled = Event()
            server.started = Event()
            if tls:
                context, server.ca = credentials(root)
                server.socket = context.wrap_socket(server.socket, server_side=True)
            scheme = "https" if tls else "http"
            server.url = f"{scheme}://127.0.0.1:{server.server_port}"
            thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
            thread.start()
            try:
                yield server
            finally:
                server.release.set()
                server.shutdown()
                thread.join()
