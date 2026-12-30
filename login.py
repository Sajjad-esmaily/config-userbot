"""Run this ONCE on your own computer to create the session string.

    pip install telethon
    python login.py

Enter API_ID/API_HASH from my.telegram.org, then your phone number and the
code Telegram sends you. It prints a SESSION_STRING: treat it like your
password. Put it only in Railway Variables, never in GitHub or chat.
"""

from telethon.sync import TelegramClient
from telethon.sessions import StringSession

api_id = int(input("API_ID: ").strip())
api_hash = input("API_HASH: ").strip()
with TelegramClient(StringSession(), api_id, api_hash) as client:
    print("\nSESSION_STRING (keep it secret):")
    print(client.session.save())
