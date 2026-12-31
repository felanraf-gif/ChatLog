"""Loopback-only HTTP receiver for the ChatLog browser extension."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY = 8 * 1024 * 1024
EXTENSION_ORIGIN = re.compile(r"^chrome-extension://[a-p]{32}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_conversation(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Body must be a JSON object")
    title = value.get("title", "Untitled conversation")
    url = value.get("url", "")
    messages = value.get("messages")
    if not isinstance(title, str) or not isinstance(url, str):
        raise ValueError("title and url must be strings")
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty list")
    if len(messages) > 5000:
        raise ValueError("too many messages")
    clean_messages = []
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("each message must be an object")
        role, content = message.get("role"), message.get("content")
        if not isinstance(role, str) or role not in {"user", "assistant", "system", "tool"}:
            role = "assistant"
        if not isinstance(content, str) or not content.strip():
            continue
        clean_messages.append({"role": role, "content": content[:200_000]})
    if not clean_messages:
        raise ValueError("no readable message content")
    supplied_id = value.get("id")
    conversation_id = (supplied_id if isinstance(supplied_id, str)
                       and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", supplied_id)
                       else hashlib.sha256((url or title).encode()).hexdigest()[:24])
    return {"id": conversation_id, "title": title[:500].strip() or "Untitled conversation",
            "url": url[:2000], "updated_at": now_iso(), "messages": clean_messages}


def init_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("""CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, url TEXT NOT NULL,
        updated_at TEXT NOT NULL, json_path TEXT NOT NULL, markdown_path TEXT NOT NULL
    )""")
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS conversation_search USING fts5(
        conversation_id UNINDEXED, title, body, tokenize='unicode61 remove_diacritics 2'
    )""")
    db.commit()
    return db


def save_conversation(data_dir: Path, conversation: dict) -> tuple[Path, Path]:
    date = conversation["updated_at"][:10]
    folder = data_dir / "archive" / date[:4] / date[5:7]
    folder.mkdir(parents=True, exist_ok=True)
    stem = conversation["id"]
    json_path, markdown_path = folder / f"{stem}.json", folder / f"{stem}.md"
    json_tmp, md_tmp = json_path.with_suffix(".json.tmp"), markdown_path.with_suffix(".md.tmp")
    json_tmp.write_text(json.dumps(conversation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [f"# {conversation['title']}", "", f"- ID: `{stem}`", f"- Updated: {conversation['updated_at']}"]
    if conversation["url"]:
        lines.append(f"- Source: {conversation['url']}")
    for message in conversation["messages"]:
        lines.extend(["", f"## {message['role'].capitalize()}", "", message["content"]])
    md_tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_tmp.replace(json_path)
    md_tmp.replace(markdown_path)
    db = init_db(data_dir / "chatlog.sqlite3")
    body = "\n".join(m["content"] for m in conversation["messages"])
    with db:
        db.execute("""INSERT INTO conversations VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET title=excluded.title, url=excluded.url,
            updated_at=excluded.updated_at, json_path=excluded.json_path,
            markdown_path=excluded.markdown_path""",
                   (stem, conversation["title"], conversation["url"], conversation["updated_at"],
                    str(json_path.relative_to(data_dir)), str(markdown_path.relative_to(data_dir))))
        db.execute("DELETE FROM conversation_search WHERE conversation_id=?", (stem,))
        db.execute("INSERT INTO conversation_search VALUES (?, ?, ?)", (stem, conversation["title"], body))
    db.close()
    try:
        from .notebooklm_export import export_conversation
        export_path = export_conversation(data_dir, conversation)
        print(f"[chatlog] NotebookLM source updated: {export_path}")
    except (OSError, ValueError) as exc:
        print(f"[chatlog] WARNING: NotebookLM export failed: {exc}")
    return json_path, markdown_path


def make_handler(data_dir: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ChatLog/0.1"

        def _json(self, status: int, payload: dict):
            raw = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self):
            origin = self.headers.get("Origin", "")
            if not EXTENSION_ORIGIN.fullmatch(origin):
                return self._json(403, {"error": "extension origin required"})
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-ChatLog-Token")
            self.send_header("Vary", "Origin")
            self.end_headers()

        def do_GET(self):
            if self.path == "/health":
                return self._json(200, {"ok": True, "service": "chatlog"})
            self._json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/conversations":
                return self._json(404, {"error": "not found"})
            if self.headers.get("Host") not in {
                f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"
            }:
                return self._json(403, {"error": "invalid host"})
            if self.headers.get("X-ChatLog-Token") != token:
                return self._json(401, {"error": "invalid token"})
            origin = self.headers.get("Origin", "")
            if origin and not EXTENSION_ORIGIN.fullmatch(origin):
                return self._json(403, {"error": "extension origin required"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_BODY:
                    raise ValueError("body size must be between 1 byte and 8 MiB")
                conversation = validate_conversation(json.loads(self.rfile.read(length)))
                json_path, markdown_path = save_conversation(data_dir, conversation)
            except (ValueError, json.JSONDecodeError) as exc:
                return self._json(400, {"error": str(exc)})
            except OSError:
                return self._json(500, {"error": "could not write archive"})
            if origin:
                raw = json.dumps({"ok": True, "id": conversation["id"]}).encode()
                self.send_response(201)
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            else:
                self._json(201, {"ok": True, "id": conversation["id"]})

        def log_message(self, fmt, *args):
            print(f"[chatlog] {self.address_string()} {fmt % args}")

    return Handler


def serve(data_dir: Path, token: str, port: int = 8765):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(data_dir, token))
    print(f"ChatLog odbiera na http://127.0.0.1:{port} (Ctrl+C kończy)")
    try:
        server.serve_forever()
    finally:
        server.server_close()


def search(data_dir: Path, query: str, limit: int = 20) -> list[tuple]:
    db = init_db(data_dir / "chatlog.sqlite3")
    try:
        return db.execute("""SELECT c.title, c.updated_at, c.url, c.markdown_path
            FROM conversation_search s JOIN conversations c ON c.id=s.conversation_id
            WHERE conversation_search MATCH ? ORDER BY rank LIMIT ?""", (query, limit)).fetchall()
    finally:
        db.close()
