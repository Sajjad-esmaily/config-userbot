"""Read-only Telegram userbot that collects proxy configs.

Logs in with a secondary Telegram account (Telethon), watches the chats
that account is a member of, extracts config links, and forwards each one
to your config bot. The bot renames, deduplicates and posts to the channel.

This program never joins chats and never posts to channels. Join source
channels/groups manually and slowly from the account itself.

Environment variables:
  API_ID, API_HASH   from https://my.telegram.org (API development tools)
  SESSION_STRING     generated once by login.py on your own computer
  COLLECT_URL        Worker collect endpoint, e.g.
                     https://config-forwarder-bot.xxx.workers.dev/collect
  COLLECT_SECRET     shared secret, same as the Worker's COLLECT_SECRET
  BOT_USERNAME       fallback only: if COLLECT_URL is empty, configs are
                     sent to this bot in Telegram private chat instead
  SOURCE_CHATS       optional comma-separated chat usernames or numeric
                     IDs (for private groups without a username) to watch;
                     empty = every chat the account is in
"""

from __future__ import annotations

import asyncio
import logging
import os
import re

import httpx

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from telethon.sessions import StringSession

logging.basicConfig(format="%(asctime)s %(levelname)s: %(message)s", level=logging.INFO)
logger = logging.getLogger("config-userbot")
VERSION = "1.0.0"

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_STRING = os.environ["SESSION_STRING"]
BOT_USERNAME = os.environ.get("BOT_USERNAME", "")
COLLECT_URL = os.environ.get("COLLECT_URL", "")
COLLECT_SECRET = os.environ.get("COLLECT_SECRET", "")
def _chat_ref(value: str):
    value = value.strip()
    return int(value) if value.lstrip("-").isdigit() else value


SOURCE_CHATS = [_chat_ref(c) for c in os.environ.get("SOURCE_CHATS", "").split(",") if c.strip()]

CONFIG_RE = re.compile(
    r"(?:vmess|vless|trojan|ss|ssr|hysteria2|hy2|tuic)://[^\s<>()\[\]{}|\"'`]+",
    re.IGNORECASE,
)
seen: set[str] = set()


def extract_configs(text: str) -> list[str]:
    found = []
    for match in CONFIG_RE.finditer(text or ""):
        cfg = match.group(0).rstrip(".,!?;:'\"")
        if cfg not in found:
            found.append(cfg)
    return found


async def main() -> None:
    client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    logger.info("Userbot v%s logged in as @%s (id %s)", VERSION, me.username, me.id)
    logger.info("Sending configs via %s; watching %s",
                COLLECT_URL or f"Telegram bot {BOT_USERNAME}",
                SOURCE_CHATS or "all chats")

    @client.on(events.NewMessage(chats=SOURCE_CHATS or None))
    async def handler(event: events.NewMessage.Event) -> None:
        if event.out:  # never react to our own messages
            return
        for cfg in extract_configs(event.raw_text):
            if cfg in seen:
                continue
            seen.add(cfg)
            try:
                if COLLECT_URL:
                    # HTTPS to the Worker: the account sends no Telegram
                    # message at all, which is much safer for the account.
                    async with httpx.AsyncClient(timeout=20) as http:
                        res = await http.post(
                            COLLECT_URL,
                            json={"configs": [cfg]},
                            headers={"x-collect-secret": COLLECT_SECRET},
                        )
                        res.raise_for_status()
                else:
                    await client.send_message(BOT_USERNAME, cfg)
                logger.info("Forwarded one config from chat %s", event.chat_id)
            except FloodWaitError as e:
                logger.warning("Flood wait %ss; pausing", e.seconds)
                await asyncio.sleep(e.seconds)
            except Exception:
                logger.exception("Could not forward config")

    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
