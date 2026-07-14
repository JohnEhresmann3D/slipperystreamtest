"""
Local paste server — receive text/images from phone and drop them into .clipboard/
Usage: python paste_server.py
Access from phone: http://<your-pc-ip>:8082
"""

import http.server
import datetime
import socket
import re
from pathlib import Path

DROP_DIR = Path(__file__).parent / ".clipboard"
DROP_DIR.mkdir(exist_ok=True)
PORT = 8082

FORM = """\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Paste to Claude</title>
<style>
  body {{ font: 16px/1.5 system-ui, sans-serif; max-width: 600px; margin: 0 auto; padding: 16px; background: #14131a; color: #e8e6f0; }}
  h2 {{ margin-top: 0; color: #c8a4f8; }}
  textarea {{ width: 100%; height: 180px; font: 14px monospace; background: #1e1d2a; color: #e8e6f0; border: 1px solid #444; border-radius: 6px; padding: 8px; box-sizing: border-box; }}
  input[type=file] {{ margin: 8px 0; }}
  button {{ background: #6a3fbf; color: #fff; border: none; border-radius: 6px; padding: 12px 28px; font-size: 16px; cursor: pointer; margin-top: 8px; }}
  button:active {{ background: #4e2e9a; }}
  .ok {{ background: #1a3a1a; border: 1px solid #4caf50; border-radius: 6px; padding: 12px; margin-bottom: 16px; color: #a5d6a7; }}
</style>
</head>
<body>
<h2>Paste to Claude</h2>
{status}
<form method="POST" enctype="multipart/form-data">
  <textarea name="text" placeholder="Paste error text, logs, or anything here…"></textarea><br>
  <label>Or attach an image / file:<br><input type="file" name="file" accept="image/*,.txt,.log"></label><br>
  <button type="submit">Send</button>
</form>
</body>
</html>
"""


def ts():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def parse_multipart(body: bytes, boundary: bytes):
    """Return dict of field_name -> list of (value_bytes, filename_or_None)."""
    result: dict[str, list[tuple[bytes, str | None]]] = {}
    delimiter = b"--" + boundary
    parts = body.split(delimiter)
    for part in parts[1:]:
        if part in (b"--\r\n", b"--", b"--\r\n--"):
            break
        if b"\r\n\r\n" not in part:
            continue
        header_block, _, content = part.partition(b"\r\n\r\n")
        # strip trailing \r\n before next boundary
        if content.endswith(b"\r\n"):
            content = content[:-2]
        headers_raw = header_block.decode("utf-8", errors="replace")
        # extract name
        m_name = re.search(r'name="([^"]*)"', headers_raw)
        if not m_name:
            continue
        name = m_name.group(1)
        # extract filename if present
        m_fname = re.search(r'filename="([^"]*)"', headers_raw)
        filename = m_fname.group(1) if m_fname else None
        result.setdefault(name, []).append((content, filename))
    return result


def sniff_ext(data: bytes, filename: str | None) -> str:
    if filename:
        suf = Path(filename).suffix.lower()
        if suf:
            return suf
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"GIF8":
        return ".gif"
    if data[:4] == b"\x89PNG":
        return ".png"
    return ".bin"


class PasteHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(fmt % args)

    def do_GET(self):
        self._send_form("")

    def do_POST(self):
        content_type = self.headers.get("Content-Type", "")
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        saved = []

        if "multipart/form-data" in content_type:
            m = re.search(r"boundary=([^\s;]+)", content_type)
            boundary = m.group(1).encode() if m else b""
            fields = parse_multipart(body, boundary)

            for text_bytes, _ in fields.get("text", []):
                text = text_bytes.decode("utf-8", errors="replace").strip()
                if text:
                    fname = DROP_DIR / f"{ts()}_text.txt"
                    fname.write_text(text, encoding="utf-8")
                    saved.append(fname.name)
                    print(f"Saved text: {fname}")

            for file_bytes, filename in fields.get("file", []):
                if file_bytes:
                    ext = sniff_ext(file_bytes, filename)
                    fname = DROP_DIR / f"{ts()}_upload{ext}"
                    fname.write_bytes(file_bytes)
                    saved.append(fname.name)
                    print(f"Saved file: {fname}")

        status = (
            f'<div class="ok">Sent: {", ".join(saved)}</div>'
            if saved
            else '<div class="ok">Nothing to save — form was empty.</div>'
        )
        self._send_form(status)

    def _send_form(self, status: str):
        body = FORM.format(status=status).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ips: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None):
            ip = info[4][0]
            if ":" not in ip and not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.append(ip)
        ips = list(dict.fromkeys(ips))
    except Exception:
        pass

    print(f"Paste server — port {PORT}")
    print(f"Drop dir: {DROP_DIR}")
    print()
    for ip in ips:
        print(f"  http://{ip}:{PORT}")
    print(f"  http://127.0.0.1:{PORT}  (local only)")
    print()
    print("Ctrl-C to stop.\n")

    httpd = http.server.HTTPServer(("0.0.0.0", PORT), PasteHandler)
    httpd.serve_forever()
