import os
import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# --- Environment variables (set these in Render) ---
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
FOOTBALL_API_KEY = os.environ["FOOTBALL_API_KEY"]

# football-data.org base URL
API_BASE = "https://api.football-data.org/v4"
HEADERS = {"X-Auth-Token": FOOTBALL_API_KEY}

# --- Helper: fetch upcoming matches for a competition ---
async def fetch_matches(competition_code: str = "PL"):
    """Fetch next 5 matches for a competition (PL = Premier League)."""
    url = f"{API_BASE}/competitions/{competition_code}/matches?status=SCHEDULED"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            return None
        data = resp.json()
        matches = data.get("matches", [])[:5]  # first 5
        return matches

# --- Telegram handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⚽ *Sports Bot ready!*\n"
        "Use /fixtures to see upcoming Premier League matches.\n"
        "Use /help for commands.",
        parse_mode="Markdown"
    )

async def fixtures(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Fetching upcoming matches… ⏳")
    matches = await fetch_matches("PL")
    if not matches:
        await update.message.reply_text("Could not fetch matches. Check API key or try later.")
        return

    lines = ["*Upcoming Premier League matches:*\n"]
    for m in matches:
        home = m["homeTeam"]["name"]
        away = m["awayTeam"]["name"]
        utc_date = m["utcDate"][:16].replace("T", " ")
        lines.append(f"• {home} vs {away} — {utc_date} UTC")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start – welcome\n"
        "/fixtures – next 5 Premier League matches\n"
        "/help – this message"
    )

# --- Main entry point ---
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("fixtures", fixtures))
    app.add_handler(CommandHandler("help", help_cmd))

    print("🤖 Bot started – polling…")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
