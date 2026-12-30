# Config Collector Userbot

[فارسی](#فارسی)

A read-only Telegram userbot (Telethon) that watches the channels and
groups a secondary account is a member of, extracts proxy configs, and
forwards each one to your config bot. The bot renames, deduplicates and
posts them to your channel. This program never joins chats and never
posts to channels.

> ⚠️ Telegram forbids automation on personal accounts. Use a secondary
> account with a real number, join source chats manually and slowly, and
> expect that the account may be limited or banned. The session string is
> full access to the account: keep it only in host variables, never in
> GitHub or chat.

## Setup

1. Create a secondary Telegram account. Wait a few days, then join source
   channels/groups manually, a few per day.
2. Go to https://my.telegram.org → API development tools, create an app,
   and copy `api_id` and `api_hash`.
3. On your own computer: `pip install telethon`, then `python login.py`.
   Enter the API values, phone number and login code. Copy the printed
   `SESSION_STRING`.
4. Deploy this folder to Railway (from GitHub) and set variables:

```text
API_ID=<api_id>
API_HASH=<api_hash>
SESSION_STRING=<session from login.py>
BOT_USERNAME=@YourConfigBot
SOURCE_CHATS=channel1,channel2
```

`SOURCE_CHATS` is optional; empty means every chat the account is in.

5. In the config bot's `wrangler.toml`, add this account's numeric ID to
   `ADMIN_IDS` (the userbot log prints it at startup), then redeploy the
   bot. Without this, the bot ignores the forwarded configs.

## فارسی

یوزربات فقط‌خواندنی با Telethon که کانال‌ها و گروه‌های اکانت دوم را زیر
نظر می‌گیرد، کانفیگ‌ها را پیدا می‌کند و برای ربات کانفیگ می‌فرستد. ربات
اسم کانال شما را می‌زند، تکراری‌ها را حذف می‌کند و در کانال پست می‌کند.
این برنامه خودش عضو جایی نمی‌شود و در کانالی پست نمی‌گذارد.

> ⚠️ تلگرام اتوماسیون روی اکانت شخصی را ممنوع کرده است. از اکانت دوم با
> شماره واقعی استفاده کنید، عضویت‌ها را دستی و آروم انجام دهید و احتمال
> محدود یا بن‌شدن اکانت را بپذیرید. سشن یعنی دسترسی کامل به اکانت؛ فقط
> در متغیرهای هاست نگهش دارید، هرگز در GitHub یا چت نگذارید.

### راه‌اندازی

۱. اکانت دوم بسازید، چند روز صبر کنید و آروم‌آروم، روزی چند تا، عضو
کانال‌ها و گروه‌های مبدأ شوید.
۲. در my.telegram.org از بخش API development tools یک اپ بسازید و
`api_id` و `api_hash` را بردارید.
۳. روی کامپیوتر خودتان `pip install telethon` و بعد `python login.py` را
اجرا کنید و `SESSION_STRING` چاپ‌شده را کپی کنید.
۴. این پوشه را روی Railway دیپلوی کنید و متغیرهای بالا را بگذارید.
۵. آیدی عددی اکانت دوم را، که در لاگ یوزربات چاپ می‌شود، به `ADMIN_IDS`
در `wrangler.toml` ربات کانفیگ اضافه کنید و ربات را دوباره دیپلوی کنید.
