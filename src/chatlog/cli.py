"""Command-line interface for ChatLog."""

from __future__ import annotations

import argparse
import getpass
import json
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

from .receiver import init_db, search, serve
from .notebooklm_export import export_all
from .notebooklm_bundle import build_bundle
from .drive_sync import authorize as drive_authorize, sync_bundle

DEFAULT_DATA_DIR = Path.home() / ".local" / "share" / "chatlog"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chatlog", description="Lokalne archiwum rozmów ChatGPT")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="utwórz bazę archiwum")
    sub.add_parser("serve", help="uruchom lokalny odbiornik")
    sub.add_parser("export", help="odbuduj eksporty Markdown do NotebookLM")
    sub.add_parser("bundle", help="zbuduj jeden zbiorczy plik Markdown dla NotebookLM")
    sub.add_parser("drive-auth", help="autoryzuj ograniczony dostęp do Google Drive")
    sub.add_parser("drive-sync", help="zsynchronizuj zbiorczy plik z Google Drive")
    sub.add_parser("search", help="wyszukaj w archiwum").add_argument("query", nargs="+")
    sub.add_parser("backup", help="utwórz archiwum ZIP z bazą i rozmowami").add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    if args.command == "init":
        db = init_db(args.data_dir / "chatlog.sqlite3")
        db.close()
        print(f"Gotowe: {args.data_dir}")
        return 0
    if args.command == "serve":
        token = getpass.getpass("Token odbiornika (ustaw ten sam w opcjach rozszerzenia): ")
        if len(token) < 24:
            parser.error("token musi mieć co najmniej 24 znaki")
        serve(args.data_dir, token)
        return 0
    if args.command == "export":
        try:
            count, paths = export_all(args.data_dir)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Błąd eksportu NotebookLM: {exc}", file=sys.stderr)
            return 2
        print(f"Wyeksportowano/odświeżono źródeł: {count}")
        print(f"Katalog: {args.data_dir / 'exports' / 'notebooklm' / 'inbox'}")
        return 0
    if args.command == "bundle":
        try:
            path, digest, words, size = build_bundle(args.data_dir)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Błąd budowania pakietu NotebookLM: {exc}", file=sys.stderr)
            return 2
        print(f"Plik: {path}")
        print(f"Rozmowy: {sum(1 for _ in (args.data_dir / 'archive').rglob('*.json')) if (args.data_dir / 'archive').exists() else 0}")
        print(f"Słowa: {words} | bajty: {size}")
        print(f"SHA-256: {digest}")
        return 0
    if args.command == "drive-auth":
        try:
            drive_authorize()
        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            print(f"Błąd autoryzacji Google Drive: {exc}", file=sys.stderr)
            return 2
        return 0
    if args.command == "drive-sync":
        try:
            result = sync_bundle(args.data_dir)
        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            print(f"Błąd synchronizacji Google Drive: {exc}", file=sys.stderr)
            return 2
        print(f"Status: {result['status']}")
        print(f"Słowa: {result['words']} | bajty: {result['bytes']}")
        print(f"SHA-256: {result['sha256']}")
        if result.get("web_view_link"):
            print(f"Drive: {result['web_view_link']}")
        return 0
    if args.command == "search":
        try:
            rows = search(args.data_dir, " ".join(args.query))
        except sqlite3.OperationalError as exc:
            print(f"Błąd wyszukiwania: {exc}", file=sys.stderr)
            return 2
        for title, updated_at, url, markdown_path in rows:
            print(f"{title}\n  {updated_at} | {args.data_dir / markdown_path}\n  {url}")
        print(f"Wyników: {len(rows)}")
        return 0
    if args.command == "backup":
        args.destination.parent.mkdir(parents=True, exist_ok=True)
        if args.destination.resolve().is_relative_to(args.data_dir.resolve()):
            parser.error("backup musi znajdować się poza katalogiem danych")
        db_path = args.data_dir / "chatlog.sqlite3"
        if not db_path.exists():
            parser.error("brak bazy; najpierw uruchom chatlog init")
        with tempfile.TemporaryDirectory(prefix="chatlog-backup-") as temp_dir:
            snapshot = Path(temp_dir) / "chatlog.sqlite3"
            source_db = sqlite3.connect(db_path)
            snapshot_db = sqlite3.connect(snapshot)
            try:
                source_db.backup(snapshot_db)
            finally:
                snapshot_db.close()
                source_db.close()
            with zipfile.ZipFile(args.destination, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(snapshot, "chatlog.sqlite3")
                for path in sorted((args.data_dir / "archive").rglob("*")) if (args.data_dir / "archive").exists() else []:
                    if path.is_file() and not path.name.endswith(".tmp"):
                        archive.write(path, path.relative_to(args.data_dir))
        print(f"Backup zapisany: {args.destination}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
