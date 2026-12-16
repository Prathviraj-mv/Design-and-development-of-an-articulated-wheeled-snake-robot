"""Demo MQTT collector, SQLite historian and local review dashboard."""
import argparse
from contextlib import closing
import csv
import datetime as dt
import html
import io
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent
DB = ROOT / "rehab_demo.sqlite3"
FIELDS = ("node", "boot", "sensor", "uptime_ms", "force_pct", "peak_pct", "active",
          "current_contact_ms", "last_contact_ms", "total_contact_ms", "contact_count", "overload")


def init_db():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS readings (
          id INTEGER PRIMARY KEY, received_utc TEXT NOT NULL, node TEXT NOT NULL,
          boot TEXT NOT NULL, sensor TEXT NOT NULL, uptime_ms INTEGER NOT NULL,
          force_pct REAL NOT NULL, peak_pct REAL NOT NULL, active INTEGER NOT NULL,
          current_contact_ms INTEGER NOT NULL, last_contact_ms INTEGER NOT NULL,
          total_contact_ms INTEGER NOT NULL, contact_count INTEGER NOT NULL, overload INTEGER NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_sensor ON readings(node, boot, sensor, id)")


def save_message(data):
    if not isinstance(data, dict) or any(k not in data for k in FIELDS):
        raise ValueError("missing fields")
    for key in ("node", "boot", "sensor"):
        if not isinstance(data[key], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", data[key]):
            raise ValueError("invalid identifier")
    if data["sensor"] not in ("thumb", "index", "palm"):
        raise ValueError("unknown sensor")
    for key in ("active", "overload"):
        if type(data[key]) is not bool:
            raise ValueError("invalid boolean")
    for key in ("uptime_ms", "current_contact_ms", "last_contact_ms", "total_contact_ms", "contact_count"):
        if type(data[key]) is not int or not 0 <= data[key] <= 4294967295:
            raise ValueError("invalid counter")
    for key in ("force_pct", "peak_pct"):
        if type(data[key]) not in (int, float) or not 0 <= data[key] <= 100:
            raise ValueError("invalid force")
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("INSERT INTO readings (received_utc," + ",".join(FIELDS) + ") VALUES (" + ",".join("?" for _ in range(len(FIELDS) + 1)) + ")", [now] + [data[k] for k in FIELDS])


def on_message(client, userdata, message):
    try:
        if len(message.payload) > 2048:
            raise ValueError("message too large")
        data = json.loads(message.payload)
        save_message(data)
        print("Received", data["node"], data["sensor"], data["force_pct"], flush=True)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        print("Ignored invalid message:", exc, flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self.respond(200, "text/html; charset=utf-8", (ROOT / "dashboard.html").read_bytes())
        elif path == "/api/latest":
            with closing(sqlite3.connect(DB)) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute("""SELECT r.* FROM readings r JOIN
                  (SELECT node, sensor, MAX(id) id FROM readings GROUP BY node, sensor) latest
                  ON r.id=latest.id ORDER BY r.node,r.sensor""").fetchall()
            self.respond(200, "application/json", json.dumps([dict(row) for row in rows]).encode())
        elif path == "/readings.csv":
            with closing(sqlite3.connect(DB)) as db:
                cur = db.execute("SELECT * FROM readings ORDER BY id")
                out = io.StringIO(newline="")
                writer = csv.writer(out)
                writer.writerow([d[0] for d in cur.description])
                writer.writerows(cur)
            self.respond(200, "text/csv; charset=utf-8", out.getvalue().encode())
        else:
            self.respond(404, "text/plain", b"Not found")

    def respond(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", required=True, help="same unique demo group as GROUP in each sketch")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", args.group):
        parser.error("group must be 1-40 letters, numbers, hyphens or underscores")
    init_db()
    topic = f"rehab6/{args.group}/telemetry"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print("Connected; subscribing to", topic, flush=True)
            client.subscribe(topic)
        else:
            print("MQTT connection failed:", reason_code, flush=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async("broker.emqx.io", 1883, 60)
    client.loop_start()
    print(f"Dashboard: http://127.0.0.1:{args.port}/", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
