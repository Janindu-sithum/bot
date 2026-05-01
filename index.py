import os
import re
import logging
import asyncio
from urllib.parse import urljoin, urlparse

# Library imports
import requests
from bs4 import BeautifulSoup
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from telethon import TelegramClient, events, types

# --- CONFIGURATION ---
# Bot Token
TOKEN = "8755766038:AAFCQokC_7YI5z6fMtwn7078y_Q152R-Rhc"

# User Client API details
api_id = 32917080
api_hash = '31ad795e1bfd596494efb278f59488a3'

# Logging Setup
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- MEDIA EXTENSIONS ---
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff')
VIDEO_EXT = ('.mp4', '.webm', '.mov', '.avi', '.mkv')
GIF_EXT = ('.gif', '.gifv')
ALL_MEDIA_EXT = IMAGE_EXT + VIDEO_EXT + GIF_EXT

def is_media_url(url):
    path = urlparse(url).path.lower()
    return path.endswith(ALL_MEDIA_EXT)

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌟 **Janux Media Extractor Bot**\n\n"
        "මට ඕනෑම වෙබ් පිටුවක Link එකක් එවන්න.\n"
        "Render වැනි Hosting එකකදී සියලුම අඩවි වැඩ කරනු ඇත."
    )

async def send_media_by_type(update: Update, media_url):
    try:
        # Render වලදී සෘජුවම media url එක එවීමට ඉඩ ලබා දෙයි
        if media_url.lower().endswith(IMAGE_EXT):
            await update.message.reply_photo(photo=media_url, caption=f"📸 Image\n{media_url[:100]}")
        elif media_url.lower().endswith(VIDEO_EXT):
            await update.message.reply_video(video=media_url, caption=f"🎥 Video\n{media_url[:100]}")
        elif media_url.lower().endswith(GIF_EXT):
            await update.message.reply_animation(animation=media_url, caption=f"🎞️ GIF\n{media_url[:100]}")
        else:
            await update.message.reply_text(f"🔗 Link: {media_url}")
    except Exception as e:
        logger.error(f"Failed to send media: {e}")
        await update.message.reply_text(f"🔗 {media_url}")

async def handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not url.startswith(("http://", "https://")):
        return

    await update.message.reply_text("🔍 Scanning webpage...")
    
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        media_urls = set()
        
        # 1. <img> and <video> tags
        for tag in soup.find_all(['img', 'video', 'source']):
            src = tag.get('src') or tag.get('data-src') or tag.get('data-original')
            if src:
                full_url = urljoin(url, src)
                if is_media_url(full_url):
                    media_urls.add(full_url)
        
        # 2. Direct links to files
        for a in soup.find_all('a', href=True):
            href = a['href']
            if is_media_url(href):
                media_urls.add(urljoin(url, href))

        if not media_urls:
            await update.message.reply_text("😞 කිසිදු Media එකක් හමු නොවීය.")
            return

        await update.message.reply_text(f"✅ Media {len(media_urls)} ක් හමු විය. එවමින් පවතී...")
        
        # Limit to 15 to avoid flood limits
        for m_url in list(media_urls)[:15]:
            await send_media_by_type(update, m_url)
            await asyncio.sleep(0.8)

    except Exception as e:
        logger.error(f"URL Error: {e}")
        await update.message.reply_text(f"⚠️ Error: {str(e)[:100]}")

# --- USER CLIENT (TELETHON) ---
client = TelegramClient('janux_session', api_id, api_hash)

@client.on(events.NewMessage(pattern=r'\.s'))
async def reply_handler(event):
    if event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg.photo or reply_msg.video:
            path = await reply_msg.download_media()
            if path:
                await client.send_file('me', path, caption="✅ Saved via .s")
                os.remove(path)
                await event.delete()

@client.on(events.Raw)
async def reaction_handler(update):
    if isinstance(update, types.UpdateMessageReactions):
        try:
            msg = await client.get_messages(update.peer, ids=update.msg_id)
            if msg and (msg.photo or msg.video) and msg.reactions:
                for r in msg.reactions.results:
                    if hasattr(r.reaction, 'emoticon') and r.reaction.emoticon == '❤️':
                        path = await msg.download_media()
                        if path:
                            await client.send_file('me', path, caption="❤️ Saved via Reaction")
                            os.remove(path)
        except: pass

# --- MAIN RUNNER ---
async def main():
    # Initialize Bot
    bot_app = ApplicationBuilder().token(TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_url))
    
    # Start Client
    print("Starting Telethon...")
    await client.start()
    
    # Start Bot
    async with bot_app:
        await bot_app.initialize()
        await bot_app.start()
        await bot_app.updater.start_polling()
        print("✅ Bot and Client are Live on Render!")
        
        # Keep both alive
        await asyncio.gather(
            client.run_until_disconnected(),
            asyncio.Event().wait()
        )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
