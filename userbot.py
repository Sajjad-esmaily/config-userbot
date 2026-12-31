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
  PING_TEST          conservative dead-server filter with delayed
                     retries, on by default; "0" forwards everything
  RETRY_DELAY        seconds between dead-server retests (default 300)
  RETRY_MAX          retests before dropping a dead config (default 3)
  PING_TIMEOUT       seconds to wait for the TCP connection (default 3)
  SOURCE_CHATS       optional comma-separated chat usernames or numeric
                     IDs (for private groups without a username) to watch;
                     empty = every chat the account is in
"""

from __future__ import annotations

import asyncio
import logging
import os
import base64
import json
import re
from urllib.parse import urlparse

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


PING_TEST = os.environ.get("PING_TEST", "1") != "0"
PING_TIMEOUT = float(os.environ.get("PING_TIMEOUT", "3"))
RETRY_DELAY = float(os.environ.get("RETRY_DELAY", "300"))
RETRY_MAX = int(os.environ.get("RETRY_MAX", "3"))
# Cap simultaneous ping tests so a burst of configs cannot overload
# this service or hammer source servers.
PING_SEMAPHORE = asyncio.Semaphore(20)


def config_host_port(cfg: str):
    try:
        if cfg.lower().startswith("vmess://"):
            payload = cfg[8:].split("#")[0]
            payload += "=" * (-len(payload) % 4)
            data = json.loads(base64.b64decode(payload))
            return data.get("add"), int(data.get("port") or 0)
        parsed = urlparse(cfg)
        return parsed.hostname, parsed.port
    except Exception:
        return None, None


async def tcp_alive(cfg: str) -> bool:
    """True if the config server accepts a TCP connection.

    UDP protocols (hysteria2/tuic) cannot be tested this way and pass.
    A TCP answer proves the server is up, not that the config's
    credentials or TLS settings are valid.
    """
    scheme = cfg.split("://")[0].lower()
    if scheme in ("hysteria2", "hy2", "tuic"):
        return True
    host, port = config_host_port(cfg)
    if not host or not port:
        return False
    async with PING_SEMAPHORE:
        return await _tcp_probe(host, port)


async def _tcp_probe(host: str, port: int) -> bool:
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=PING_TIMEOUT)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True
    except (ConnectionRefusedError, ConnectionResetError):
        return False  # server explicitly refused: really dead
    except Exception as e:
        # DNS failure means the domain does not exist: dead.
        # Timeout or anything else may just mean foreign IPs are blocked
        # while the server works from Iran, so keep the config.
        return "Name or service not known" not in str(e) and "getaddrinfo failed" not in str(e)


async def main() -> None:
    client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    logger.info("Userbot v%s logged in as @%s (id %s)", VERSION, me.username, me.id)
    logger.info("Sending configs via %s; watching %s",
                COLLECT_URL or f"Telegram bot {BOT_USERNAME}",
                SOURCE_CHATS or "all chats")

    async def forward(cfg: str) -> None:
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
            logger.info("Forwarded one config")
        except FloodWaitError as e:
            logger.warning("Flood wait %ss; pausing", e.seconds)
            await asyncio.sleep(e.seconds)
        except Exception:
            logger.exception("Could not forward config")

    async def retry_dead(cfg: str, attempt: int) -> None:
        # A server may be restarting; retest after a delay instead of
        # dropping the config on the first failure.
        await asyncio.sleep(RETRY_DELAY)
        if await tcp_alive(cfg):
            logger.info("Dead config came back after retry %s; forwarding", attempt)
            await forward(cfg)
        elif attempt < RETRY_MAX:
            logger.info("Config still dead (retry %s/%s); waiting again", attempt, RETRY_MAX)
            asyncio.create_task(retry_dead(cfg, attempt + 1))
        else:
            logger.info("Dropped config still dead after %s retries: %s", RETRY_MAX, cfg[:60])

    @client.on(events.NewMessage(chats=SOURCE_CHATS or None))
    async def handler(event: events.NewMessage.Event) -> None:
        if event.out:  # never react to our own messages
            return
        for cfg in extract_configs(event.raw_text):
            if cfg in seen:
                continue
            seen.add(cfg)
            if PING_TEST and not await tcp_alive(cfg):
                logger.info("Config server dead now; retrying in %ss: %s",
                            int(RETRY_DELAY), cfg[:60])
                asyncio.create_task(retry_dead(cfg, 1))
                continue
            await forward(cfg)

    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
