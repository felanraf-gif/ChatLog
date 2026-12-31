"""OAuth-scoped synchronization of the ChatLog knowledge bundle to Google Drive."""
from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_NAME = "ChatLog"
FILE_NAME = "ChatLog - Baza wiedzy.md"
CONFIG_DIR = Path.home() / ".config" / "chatlog"
CLIENT_FILE = CONFIG_DIR / "google-drive-client.json"
TOKEN_FILE = CONFIG_DIR / "google-drive-token.json"
STATE_FILE = CONFIG_DIR / "drive-sync.json"


def _secure_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(CONFIG_DIR, 0o700)


def _write_private(path: Path, content: str) -> None:
    _secure_dir()
    temporary = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    os.chmod(path, 0o600)


def _read_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {}
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return state if isinstance(state, dict) else {}


def _save_state(state: dict[str, Any]) -> None:
    _write_private(STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2) + "\n")


def authorize() -> None:
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise RuntimeError("Brak bibliotek Google. Zainstaluj requirements-drive.txt w środowisku ChatLog.") from exc
    if not CLIENT_FILE.is_file():
        raise FileNotFoundError(
            f"Brak pliku OAuth: {CLIENT_FILE}. Pobierz klienta OAuth typu Desktop app z Google Cloud Console."
        )
    credentials = InstalledAppFlow.from_client_secrets_file(
        str(CLIENT_FILE), SCOPES
    ).run_local_server(port=0, open_browser=True, access_type="offline", prompt="consent")
    _write_private(TOKEN_FILE, credentials.to_json())
    print("Autoryzacja Google Drive zapisana lokalnie (zakres drive.file).")


def _service():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Brak bibliotek Google. Zainstaluj requirements-drive.txt w środowisku ChatLog.") from exc
    if not TOKEN_FILE.is_file():
        raise FileNotFoundError("Brak autoryzacji Google Drive. Najpierw uruchom: chatlog drive-auth")
    info = TOKEN_FILE.stat()
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise PermissionError("Plik tokenu Google ma zbyt szerokie uprawnienia; wymagane 0600.")
    credentials = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        _write_private(TOKEN_FILE, credentials.to_json())
    if not credentials.valid:
        raise RuntimeError("Token Google jest nieważny. Ponów autoryzację: chatlog drive-auth")
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def _find_folder(service) -> str:
    state = _read_state()
    folder_id = state.get("folder_id")
    if folder_id:
        try:
            item = service.files().get(fileId=folder_id, fields="id,name,mimeType,trashed").execute()
            if item.get("name") == FOLDER_NAME and item.get("mimeType") == "application/vnd.google-apps.folder" and not item.get("trashed"):
                return folder_id
        except HttpError as exc:
            if exc.resp.status != 404:
                raise
    response = service.files().list(
        q="name = 'ChatLog' and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
        spaces="drive", pageSize=20, fields="files(id,name,mimeType)"
    ).execute()
    folders = response.get("files", [])
    if folders:
        folder_id = folders[0]["id"]
    else:
        folder = service.files().create(
            body={"name": FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"},
            fields="id,name"
        ).execute()
        folder_id = folder["id"]
    state["folder_id"] = folder_id
    _save_state(state)
    return folder_id


def sync_bundle(data_dir: Path) -> dict[str, Any]:
    try:
        from googleapiclient.http import MediaFileUpload
        from googleapiclient.errors import HttpError
    except ImportError as exc:
        raise RuntimeError("Brak bibliotek Google. Zainstaluj requirements-drive.txt w środowisku ChatLog.") from exc
    from .notebooklm_bundle import build_bundle

    path, digest, words, size = build_bundle(data_dir)
    state = _read_state()
    if state.get("last_sha256") == digest and state.get("file_id"):
        return {"status": "unchanged", "words": words, "bytes": size, "sha256": digest}

    service = _service()
    folder_id = _find_folder(service)
    file_id = state.get("file_id")
    item = None
    if file_id:
        try:
            item = service.files().get(fileId=file_id, fields="id,name,mimeType,parents,trashed").execute()
        except HttpError as exc:
            if exc.resp.status != 404:
                raise
            item = None
        if item and (
            item.get("name") != FILE_NAME
            or item.get("mimeType") != "text/markdown"
            or item.get("trashed")
            or folder_id not in item.get("parents", [])
        ):
            raise RuntimeError("Zapisany identyfikator Drive nie wskazuje na oczekiwany plik Markdown w folderze ChatLog; przerwano bez zmian.")

    media = MediaFileUpload(str(path), mimetype="text/markdown", resumable=True)
    if item:
        result = service.files().update(
            fileId=file_id, media_body=media,
            body={"name": FILE_NAME}, fields="id,name,mimeType,webViewLink"
        ).execute()
    else:
        result = service.files().create(
            body={"name": FILE_NAME, "mimeType": "text/markdown", "parents": [folder_id]},
            media_body=media, fields="id,name,mimeType,webViewLink"
        ).execute()
        file_id = result["id"]

    state.update({
        "folder_id": folder_id,
        "file_id": file_id,
        "last_sha256": digest,
        "last_word_count": words,
        "last_byte_count": size,
    })
    _save_state(state)
    return {
        "status": "uploaded",
        "file_id": file_id,
        "name": result.get("name", FILE_NAME),
        "web_view_link": result.get("webViewLink"),
        "words": words,
        "bytes": size,
        "sha256": digest,
    }
