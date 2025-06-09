#!/usr/bin/env python3
"""LAN File Share — Transfer files between devices on a local network without internet."""

import os
import socket
from pathlib import Path
from flask import Flask, request, jsonify, send_file, render_template, Response, stream_with_context
from werkzeug.utils import secure_filename
import requests as http_client
from discovery import PeerDiscovery

SHARED_DIR = Path("shared_files")
SHARED_DIR.mkdir(exist_ok=True)

SERVER_PORT = int(os.environ.get("PORT", 5000))
DEVICE_NAME = os.environ.get("DEVICE_NAME", socket.gethostname())

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024 * 1024  # 10 GB

discovery = PeerDiscovery(DEVICE_NAME, SERVER_PORT)


def _file_info(path: Path) -> dict:
    stat = path.stat()
    return {"name": path.name, "size": stat.st_size, "modified": stat.st_mtime}


@app.route("/")
def index():
    return render_template("index.html", device_name=DEVICE_NAME, port=SERVER_PORT)


@app.route("/api/files")
def list_files():
    files = [_file_info(f) for f in sorted(SHARED_DIR.iterdir()) if f.is_file()]
    return jsonify(files)


@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    filename = secure_filename(file.filename)
    dest = SHARED_DIR / filename
    stem, suffix = Path(filename).stem, Path(filename).suffix
    counter = 1
    while dest.exists():
        dest = SHARED_DIR / f"{stem}_{counter}{suffix}"
        counter += 1

    file.save(dest)
    return jsonify({"success": True, "filename": dest.name})


@app.route("/api/download/<filename>")
def download_file(filename):
    path = SHARED_DIR / secure_filename(filename)
    if not path.exists():
        return jsonify({"error": "File not found"}), 404
    return send_file(path, as_attachment=True)


@app.route("/api/delete/<filename>", methods=["DELETE"])
def delete_file(filename):
    path = SHARED_DIR / secure_filename(filename)
    if path.exists():
        path.unlink()
        return jsonify({"success": True})
    return jsonify({"error": "File not found"}), 404


@app.route("/api/peers")
def get_peers():
    return jsonify(discovery.get_peers())


@app.route("/api/peer-files")
def peer_files():
    ip = request.args.get("ip", "")
    port = request.args.get("port", "")
    if not ip or not port:
        return jsonify({"error": "Missing ip or port"}), 400
    try:
        resp = http_client.get(f"http://{ip}:{port}/api/files", timeout=5)
        return jsonify(resp.json())
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


@app.route("/api/peer-download")
def peer_download():
    ip = request.args.get("ip", "")
    port = request.args.get("port", "")
    filename = request.args.get("file", "")
    if not ip or not port or not filename:
        return jsonify({"error": "Missing required params"}), 400

    def generate():
        with http_client.get(
            f"http://{ip}:{port}/api/download/{filename}",
            stream=True,
            timeout=120,
        ) as r:
            r.raise_for_status()
            for chunk in r.iter_content(chunk_size=65536):
                if chunk:
                    yield chunk

    safe_name = os.path.basename(filename)
    headers = {"Content-Disposition": f'attachment; filename="{safe_name}"'}
    try:
        return Response(
            stream_with_context(generate()),
            content_type="application/octet-stream",
            headers=headers,
        )
    except Exception as exc:
        return jsonify({"error": str(exc)}), 502


if __name__ == "__main__":
    discovery.start()
    try:
        local_ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        local_ip = "127.0.0.1"

    print(f"\n  LAN File Share")
    print(f"  ─────────────────────────────")
    print(f"  Device  : {DEVICE_NAME}")
    print(f"  Local   : http://localhost:{SERVER_PORT}")
    print(f"  Network : http://{local_ip}:{SERVER_PORT}")
    print(f"  Folder  : {SHARED_DIR.resolve()}")
    print(f"\n  Open the URL above in any browser on this device.")
    print(f"  Other devices on the same network can connect to the Network URL.\n")

    app.run(host="0.0.0.0", port=SERVER_PORT, debug=False, threaded=True)
