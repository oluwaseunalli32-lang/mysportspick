import os
import json
import random
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from telegram.error import Forbidden, TelegramError

# --- Configuration ---
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_URL = "https://t.me/MY_SPORT_PICK"
ADMIN_IDS = [8418353564, 2041265890, 8297728256]
DB_FILE = "users.json"

# --- Promotional Reminder Messages ---
REMINDER_MESSAGES = [
    "🔥 **Looking for guaranteed wins today?** 🔥\n\nJoin our main channel for the best sport picks and expert analysis. Don't miss out!",
    "🏆 **Stop losing, start winning!** 🏆\n\nGet our VIP guaranteed games directly in our channel. Click below to join now!",
    "⚡ **Daily Winning Picks!** ⚡\n\nOur experts have analyzed today's matches. Join the channel to get the best sport picks!",
    "💰 **Ready to win big?** 💰\n\nClick the button below to join our main channel for exclusive sports predictions, guaranteed games, and massive wins!"
]

# Setup logging
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)

# --- Database Helpers ---
def load_users() -> set:
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_users(users: set):
    with open(DB_FILE, "w") as f:
        json.dump(list(users), f)

user_db = load_users()

# --- Keyboard Helper ---
def get_join_keyboard():
    keyboard = [[InlineKeyboardButton("🔥 JOIN CHANNEL FOR VIP PICKS 🔥", url=CHANNEL_URL)]]
    return InlineKeyboardMarkup(keyboard)

# --- User Commands ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Check if the user is an admin
    if user_id in ADMIN_IDS:
        await show_admin_panel(update, context)
        return

    # Save normal users
    if user_id not in user_db:
        user_db.add(user_id)
        save_users(user_db)

    welcome_text = (
        "👋 **Welcome to the Sports Predictions Bot!**\n\n"
        "Get access to the best sport picks, guaranteed games, and daily wins.\n\n"
        "👇 **Click the button below to join our main channel!**"
    )
    await update.message.reply_text(welcome_text, reply_markup=get_join_keyboard(), parse_mode="Markdown")

# --- Admin Commands ---
async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total_users = len(user_db)
    panel_text = (
        "🛠 **ADMIN CONTROL PANEL** 🛠\n\n"
        f"📊 **Total Users in Bot:** {total_users}\n\n"
        "📢 **How to Broadcast:**\n"
        "Use the command `/broadcast <your message>` to send a message to all users."
    )
    await update.message.reply_text(panel_text, parse_mode="Markdown")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Security check
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return

    # Get the message to broadcast
    if not context.args:
        await update.message.reply_text("Usage: `/broadcast Your message here`", parse_mode="Markdown")
        return

    broadcast_message = " ".join(context.args)
    success_count = 0
    fail_count = 0
    
    status_msg = await update.message.reply_text("⏳ Broadcasting started...")

    for uid in list(user_db):
        try:
            await context.bot.send_message(
                chat_id=uid, 
                text=broadcast_message, 
                reply_markup=get_join_keyboard(),
                parse_mode="Markdown"
            )
            success_count += 1
            # Avoid hitting Telegram's rate limits (max ~30 msgs/sec)
            await asyncio.sleep(0.05) 
        except Forbidden:
            # User blocked the bot
            fail_count += 1
        except TelegramError:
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
        
        logging.info("Starting 12-hour reminder broadcast...")
        message = random.choice(REMINDER_MESSAGES)
        
        for uid in list(user_db):
            try:
                await app.bot.send_message(
                    chat_id=uid,
                    text=message,
                    reply_markup=get_join_keyboard(),
                    parse_mode="Markdown"
                )
                await asyncio.sleep(0.05) # Anti-spam delay
            except Exception as e:
                logging.error(f"Failed to send reminder to {uid}: {e}")
                
        logging.info("12-hour reminder broadcast completed.")

# --- Application Setup ---
async def post_init(app: Application):
    """Starts the background reminder loop when the bot boots up."""
    app.create_task(reminder_task(app))

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).post_init(post_init).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", broadcast))

    print("🤖 Sports Channel Bot is running...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
