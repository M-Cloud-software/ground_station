#!/usr/bin/env python3
"""
ground_station_server.py
Run this on your laptop to receive detection data from the Jetson.

Usage:
    python3 ground_station_server.py
    python3 ground_station_server.py --port 8080 --save-dir ./detections

Each time the Jetson sends a detection the server will:
  - Print the timestamp, drone GPS, and each target's GPS to the terminal
  - Save the annotated JPEG image to --save-dir with a timestamp filename

Requirements:
    pip install pillow        (for saving images — or use opencv-python)

No ROS2 required. Run this on any machine with Python 3.8+.
"""

import argparse
import cgi
import io
import json
import os
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer


# ── Globals set from args ──────────────────────────────────────────────────────
SAVE_DIR = './detections'


class DetectionHandler(BaseHTTPRequestHandler):

    def do_POST(self):
        if self.path != '/detection':
            self.send_response(404)
            self.end_headers()
            return

        # ── Parse multipart body ───────────────────────────────────────────────
        content_type = self.headers.get('Content-Type', '')
        if 'multipart/form-data' not in content_type:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Expected multipart/form-data')
            return

        length = int(self.headers.get('Content-Length', 0))
        raw    = self.rfile.read(length)

        fields = _parse_multipart(content_type, raw)

        json_bytes  = fields.get('json')
        image_bytes = fields.get('image')

        if not json_bytes:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Missing json field')
            return

        # ── Parse JSON ─────────────────────────────────────────────────────────
        try:
            data = json.loads(json_bytes.decode())
        except json.JSONDecodeError as e:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(f'JSON error: {e}'.encode())
            return

        # ── Print to terminal ──────────────────────────────────────────────────
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        n  = len(data.get('detections', []))

        print(f'\n[{ts}]  {n} detection(s)')
        print(f'  Drone position : lat={data.get("drone_lat", "?"):.6f}  '
              f'lon={data.get("drone_lon", "?"):.6f}  '
              f'alt={data.get("drone_alt", "?")}m')

        for i, det in enumerate(data.get('detections', [])):
            print(f'  [{i}] {det.get("label", "?")}  '
                  f'pixels={det.get("pixel_count", "?")}  '
                  f'target → lat={det.get("target_lat", "?"):.6f}  '
                  f'lon={det.get("target_lon", "?"):.6f}')

        # ── Save image ─────────────────────────────────────────────────────────
        if image_bytes:
            os.makedirs(SAVE_DIR, exist_ok=True)
            filename = datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.jpg'
            filepath = os.path.join(SAVE_DIR, filename)
            with open(filepath, 'wb') as f:
                f.write(image_bytes)
            print(f'  Image saved    : {filepath}')

            # Also save the JSON alongside the image
            json_path = filepath.replace('.jpg', '.json')
            with open(json_path, 'w') as f:
                json.dump(data, f, indent=2)

        # ── Respond ────────────────────────────────────────────────────────────
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'OK')

    # Suppress default request logging (replace with nothing, or keep for debug)
    def log_message(self, format, *args):
        pass


# ── Minimal multipart parser (no external deps) ───────────────────────────────

def _parse_multipart(content_type: str, body: bytes) -> dict:
    """Returns dict of field_name -> bytes."""
    # Extract boundary from Content-Type header
    boundary = None
    for part in content_type.split(';'):
        part = part.strip()
        if part.startswith('boundary='):
            boundary = part[len('boundary='):].strip().encode()
            break

    if not boundary:
        return {}

    fields = {}
    delimiter = b'--' + boundary
    parts = body.split(delimiter)

    for part in parts:
        if part in (b'', b'--\r\n', b'--'):
            continue
        # Split headers from body at first double CRLF
        if b'\r\n\r\n' not in part:
            continue
        headers_raw, content = part.split(b'\r\n\r\n', 1)
        # Strip trailing CRLF from content
        if content.endswith(b'\r\n'):
            content = content[:-2]

        # Parse Content-Disposition to get field name
        name = None
        for line in headers_raw.split(b'\r\n'):
            if b'Content-Disposition' in line:
                for segment in line.split(b';'):
                    segment = segment.strip()
                    if segment.startswith(b'name='):
                        name = segment[5:].strip(b'"').decode()
        if name:
            fields[name] = content

    return fields


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    global SAVE_DIR

    parser = argparse.ArgumentParser(description='MCLOUD ground station server')
    parser.add_argument('--port',     type=int, default=8080,
                        help='Port to listen on (default: 8080)')
    parser.add_argument('--host',     type=str, default='0.0.0.0',
                        help='Host to bind to (default: 0.0.0.0 = all interfaces)')
    parser.add_argument('--save-dir', type=str, default='./detections',
                        help='Directory to save images and JSON (default: ./detections)')
    args = parser.parse_args()

    SAVE_DIR = args.save_dir
    os.makedirs(SAVE_DIR, exist_ok=True)

    server = HTTPServer((args.host, args.port), DetectionHandler)

    print(f'Ground station server listening on {args.host}:{args.port}')
    print(f'Saving detections to: {os.path.abspath(SAVE_DIR)}')
    print('Waiting for detections from Jetson...\n')
    print('─' * 50)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down.')
        server.shutdown()


if __name__ == '__main__':
    main()
