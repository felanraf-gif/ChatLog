from pathlib import Path
from chatlog.receiver import serve

TOKEN_FILE = Path.home() / '.config' / 'chatlog' / 'receiver.token'
token = TOKEN_FILE.read_text(encoding='ascii').strip()
if len(token) < 24:
    raise SystemExit('ChatLog token file is missing or invalid.')
serve(Path.home() / '.local' / 'share' / 'chatlog', token)
