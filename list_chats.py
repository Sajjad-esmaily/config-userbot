"""List every chat the account is in, with numeric IDs.

Run on your computer with the same values as login.py. Useful for private
groups that have no username: copy the numeric ID into SOURCE_CHATS.
"""

import os
from urllib.parse import parse_qs, urlparse

from telethon import connection
from telethon.sessions import StringSession
from telethon.sync import TelegramClient

api_id = int(os.environ.get("API_ID") or input("API_ID: ").strip())
api_hash = os.environ.get("API_HASH") or input("API_HASH: ").strip()
session = os.environ.get("SESSION_STRING") or input("SESSION_STRING: ").strip()
choice = input("MTProto proxy link, or SOCKS5 host:port, or empty: ").strip()

proxy = None
conn = None
if "proxy?" in choice:
    import base64
    q = parse_qs(urlparse(choice).query)
    secret = q["secret"][0]
    try:
        bytes.fromhex(secret)
    except ValueError:
        secret = base64.urlsafe_b64decode(secret + "=" * (-len(secret) % 4)).hex()
    proxy = (q["server"][0], int(q["port"][0]), secret)
    conn = connection.ConnectionTcpMTProxyRandomizedIntermediate
elif ":" in choice:
    import socks
    host, port = choice.rsplit(":", 1)
    proxy = (socks.SOCKS5, host, int(port))

with TelegramClient(StringSession(session), api_id, api_hash,
                    proxy=proxy, connection=conn) as client:
    for dialog in client.iter_dialogs():
        username = f"@{dialog.entity.username}" if getattr(dialog.entity, "username", None) else "-"
        print(f"{dialog.id}\t{username}\t{dialog.name}")
