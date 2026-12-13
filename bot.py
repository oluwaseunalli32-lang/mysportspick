import os
import random
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.error import Forbidden, TelegramError
from upstash_redis import Redis

# --- Configuration ---
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_URL = "https://t.me/MY_SPORT_PICK"
WEBSITE_URL = "https://whop.com/mysportpick/mysportpick/"
DISCORD_URL = "https://discord.gg/mysportpick"
ADMIN_IDS = [8418353564, 2041265890, 8297728256]

# Upstash Redis credentials (set these in Render Environment Variables)
UPSTASH_URL = os.environ["UPSTASH_REDIS_REST_URL"]
UPSTASH_TOKEN = os.environ["UPSTASH_REDIS_REST_TOKEN"]

# Initialize Redis client
redis = Redis(url=UPSTASH_URL, token=UPSTASH_TOKEN)
# Workaround to prevent the format_response traceback error
redis.format_return = False 

USERS_KEY = "bot_users"

# --- Promotional Reminder Messages ---
REMINDER_MESSAGES = [
    "🔥 **Looking for guaranteed wins today?** 🔥\n\nJoin our platforms for the best sport picks and expert analysis. Don't miss out!",
    "🏆 **Stop losing, start winning!** 🏆\n\nGet our VIP guaranteed games directly through our channel, website, or Discord. Click below!",
    "⚡ **Daily Winning Picks!** ⚡\n\nOur experts have analyzed today's matches. Join our platforms to get the best sport picks!",
    "💰 **Ready to win big?** 💰\n\nClick the buttons below to access exclusive sports predictions, guaranteed games, and massive wins!"
]

# Setup logging
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Database Helpers ---
def get_all_users() -> list:
    """Fetch all user IDs stored in the Redis set."""
    try:
        members = redis.smembers(USERS_KEY)
        return [int(uid) for uid in members] if members else []
    except Exception as e:
        logger.error(f"Redis error in get_all_users: {e}")
        return []

def add_user(user_id: int):
    """Add a user ID to the Redis set."""
    try:
        redis.sadd(USERS_KEY, user_id)
    except Exception as e:
        logger.error(f"Redis error in add_user: {e}")

# --- Keyboard Helper ---
def get_main_keyboard():
    """Creates the main inline keyboard with Channel, Website, and Discord links."""
    keyboard = [
        [InlineKeyboardButton("🔥 JOIN TELEGRAM CHANNEL 🔥", url=CHANNEL_URL)],
        [
            InlineKeyboardButton("🌐 Visit Website", url=WEBSITE_URL),
            InlineKeyboardButton("💬 Join Discord", url=DISCORD_URL)
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

# --- Error Handler ---
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error to prevent the bot from crashing."""
    logger.error("Exception while handling an update:", exc_info=context.error)

# --- User Commands ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Check if the user is an admin
    if user_id in ADMIN_IDS:
        await show_admin_panel(update, context)
        return

    # Save normal users to Upstash
    add_user(user_id)

    welcome_text = (
        "👋 **Welcome to My Sports Pick!**\n\n"
        "Get access to the best sport picks, guaranteed games, and daily wins.\n\n"
        "👇 **Click the buttons below to connect with us everywhere!**"
    )
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(), parse_mode="Markdown")

# --- Admin Commands ---
async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total_users = len(get_all_users())
    panel_text = (
        "🛠 **ADMIN CONTROL PANEL** 🛠\n\n"
        f"📊 **Total Users in Bot:** {total_users}\n\n"
        "📢 **How to Broadcast:**\n"
        "Reply to any message (text or photo) with `/broadcast` to send it to all users."
    )
    await update.message.reply_text(panel_text, parse_mode="Markdown")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Security check
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return

    # Check if the admin is replying to a message
    if not update.message.reply_to_message:
        await update.message.reply_text(
            "Usage: Reply to the message (text or photo) you want to broadcast with `/broadcast`.",
            parse_mode="Markdown"
        )
        return

    target_message = update.message.reply_to_message
    all_users = get_all_users()
    
    if not all_users:
        await update.message.reply_text("❌ No users found in the database.")
        return

    success_count = 0
    fail_count = 0
    
    status_msg = await update.message.reply_text(f"⏳ Broadcasting to {len(all_users)} users...")

    for uid in all_users:
        try:
            # If the original message contains a photo, send it as a photo broadcast
            if target_message.photo:
                await context.bot.send_photo(
                    chat_id=uid,
                    photo=target_message.photo[-1].file_id,
                    caption=target_message.caption or "",
                    reply_markup=get_main_keyboard(),
                    parse_mode="Markdown"
                )
            # Otherwise, send it as a text broadcast
            else:
                await context.bot.send_message(
                    chat_id=uid,
                    text=target_message.text or "No text provided.",
                    reply_markup=get_main_keyboard(),
                    parse_mode="Markdown"
                )
            success_count += 1
            # Avoid hitting Telegram's rate limits (max ~30 msgs/sec)
            await asyncio.sleep(0.05) 
        except Forbidden:
            # User blocked the bot
            fail_count += 1
        except Exception as e:
            logger.error(f"Broadcast error for {uid}: {e}")
            fail_count += 1

    await status_msg.edit_text(
        f"✅ **Broadcast Completed!**\n\n"
        f"Successful: {success_count}\n"
        f"Failed (Blocked/Deleted): {fail_count}",
        parse_mode="Markdown"
    )

# --- 12-Hour Background Reminder System ---
async def reminder_task(app: Application):
    """Runs in the background, sending a message every 12 hours."""
    while True:
        # Wait 12 hours (12 * 60 * 60 seconds)
        await asyncio.sleep(12 * 60 * 60)
        
        logger.info("Starting 12-hour reminder broadcast...")
        message = random.choice(REMINDER_MESSAGES)
        all_users = get_all_users()
        
        for uid in all_users:
            try:
                await app.bot.send_message(
                    chat_id=uid,
                    text=message,
                    reply_markup=get_main_keyboard(),
                    parse_mode="Markdown"
                )
                await asyncio.sleep(0.05) # Anti-spam delay
            except Exception as e:
                logger.error(f"Failed to send reminder to {uid}: {e}")
                
        logger.info("12-hour reminder broadcast completed.")

# --- Application Setup ---
async def post_init(app: Application):
    """Starts the background reminder loop when the bot boots up."""
    app.create_task(reminder_task(app))

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).post_init(post_init).build()

    # Register Error Handler
    app.add_error_handler(error_handler)

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", broadcast))

    logger.info("🤖 My Sports Pick Bot is running with Upstash Redis...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
