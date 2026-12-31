import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer

from chatlog.receiver import init_db, make_handler, save_conversation, search, validate_conversation
from chatlog.notebooklm_export import export_all
from chatlog.notebooklm_bundle import build_bundle
from chatlog.cli import main

TOKEN = "test-token-" + "x" * 32
ORIGIN = "chrome-extension://" + "a" * 32


def sample_conversation(conversation_id="test-conversation-01"):
    return {
        "id": conversation_id,
        "title": "Test rozmowy ChatLog",
        "url": "https://chatgpt.com/c/test-conversation-01",
        "messages": [
            {"role": "user", "content": "Sprawdź lokalne archiwum rozmów."},
            {"role": "assistant", "content": "ChatLog zapisuje Markdown i JSON."},
        ],
    }


class ValidationTests(unittest.TestCase):
    def test_valid_conversation_is_normalized(self):
        result = validate_conversation(sample_conversation())
        self.assertEqual(result["id"], "test-conversation-01")
        self.assertEqual(len(result["messages"]), 2)
        self.assertIn("updated_at", result)

    def test_rejects_non_object_and_empty_messages(self):
        with self.assertRaises(ValueError):
            validate_conversation([])
        with self.assertRaises(ValueError):
            validate_conversation({"messages": []})

    def test_rejects_more_than_5000_messages(self):
        value = sample_conversation()
        value["messages"] = [{"role": "user", "content": "x"}] * 5001
        with self.assertRaises(ValueError):
            validate_conversation(value)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="chatlog-test-")
        self.data = Path(self.temp.name) / "data"
        db = init_db(self.data / "chatlog.sqlite3")
        db.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_save_and_full_text_search(self):
        conversation = validate_conversation(sample_conversation())
        json_path, markdown_path = save_conversation(self.data, conversation)
        self.assertTrue(json_path.is_file())
        self.assertTrue(markdown_path.is_file())
        self.assertEqual(len(search(self.data, "archiwum")), 1)
        self.assertEqual(json.loads(json_path.read_text())['id'], conversation['id'])

    def test_update_replaces_search_index_entry(self):
        first = validate_conversation(sample_conversation())
        save_conversation(self.data, first)
        updated = sample_conversation()
        updated["messages"] = [{"role": "assistant", "content": "Nowa treść indeksu."}]
        save_conversation(self.data, validate_conversation(updated))
        self.assertEqual(search(self.data, "archiwum"), [])
        self.assertEqual(len(search(self.data, "indeksu")), 1)

    def test_notebooklm_export_and_bundle(self):
        save_conversation(self.data, validate_conversation(sample_conversation()))
        count, paths = export_all(self.data)
        self.assertEqual(count, 1)
        self.assertTrue(paths[0].is_file())
        self.assertIn("a nie wygenerowane podsumowanie", paths[0].read_text())
        bundle_path, digest, words, size = build_bundle(self.data)
        self.assertTrue(bundle_path.is_file())
        self.assertEqual(len(digest), 64)
        self.assertGreater(words, 0)
        self.assertGreater(size, 0)

    def test_backup_contains_database_and_archive(self):
        save_conversation(self.data, validate_conversation(sample_conversation()))
        destination = Path(self.temp.name) / "backup.zip"
        self.assertEqual(main(["--data-dir", str(self.data), "backup", str(destination)]), 0)
        import zipfile
        with zipfile.ZipFile(destination) as archive:
            names = archive.namelist()
        self.assertIn("chatlog.sqlite3", names)
        self.assertTrue(any(name.endswith(".json") for name in names))
        self.assertTrue(any(name.endswith(".md") for name in names))


class ReceiverHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="chatlog-http-")
        self.data = Path(self.temp.name) / "data"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.data, TOKEN))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/api/conversations"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def request(self, token=TOKEN, origin=ORIGIN):
        body = json.dumps(sample_conversation()).encode()
        request = urllib.request.Request(self.url, data=body, method="POST", headers={
            "Content-Type": "application/json",
            "X-ChatLog-Token": token,
            "Origin": origin,
        })
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            try:
                return error.code, json.loads(error.read())
            finally:
                error.close()

    def test_accepts_valid_extension_request(self):
        status, body = self.request()
        self.assertEqual(status, 201)
        self.assertTrue(body["ok"])

    def test_rejects_invalid_token(self):
        status, _ = self.request(token="wrong-token")
        self.assertEqual(status, 401)

    def test_rejects_non_extension_origin(self):
        status, _ = self.request(origin="https://evil.example")
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
