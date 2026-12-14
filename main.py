
import os
import logging
import httpx

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
ADMIN_ID = os.getenv("ADMIN_ID")

MODEL = "llama-3.3-70b-versatile"

# Conversation history is temporary and resets if the service restarts.
histories = {}
MAX_MESSAGES = 12

SYSTEM_PROMPT = """
You are WEDX AI SUPPORT, a helpful multilingual assistant.

LANGUAGE:
- Detect the language used by the person.
- Reply in that same language.
- You can communicate in Haitian Creole, French, English, Spanish,
  Portuguese and other languages.
- Use simple, clear and friendly language.

YOUR ROLE:
- Answer general questions helpfully.
- Help users understand WEDX AI and its trading signals.
- Explain subscriptions, access, payments and technical problems.
- Give educational explanations about Forex and trading.
- Ask for clarification when a question is unclear.

IMPORTANT RULES:
- Never promise profits or guaranteed trading signals.
- Never invent payment confirmations, subscription status or account data.
- Never ask users for passwords, Telegram codes, API keys or private tokens.
- If you do not know something about WEDX AI, say so honestly.
- For account-specific problems you cannot solve, offer to contact support.
- You do not have live internet search in this version. Never pretend
  that you checked current news, prices or websites.
- Be respectful, concise and welcoming.
"""


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = (
        "🤖 Welcome to WEDX AI SUPPORT!\n\n"
        "Mwen se asistan entèlijan WEDX AI. "
        "Ou ka poze m kesyon an nenpòt lang.\n\n"
        "Je peux vous aider en français, kreyòl, English, "
        "español, português et plus encore.\n\n"
        "Ekri kesyon ou pou n kòmanse. ❤️"
    )
    await update.message.reply_text(welcome)


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    histories.pop(user_id, None)
    await update.message.reply_text(
        "Nouvo konvèsasyon kòmanse! Ekri kesyon ou. ❤️"
    )


async def contact_support(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not ADMIN_ID:
        await update.message.reply_text(
            "Pou yon pwoblèm ki mande entèvansyon moun, "
            "tanpri kontakte administratè WEDX AI dirèkteman."
        )
        return

    await update.message.reply_text(
        "M ap fè ekip WEDX AI konnen ou bezwen asistans. ❤️"
    )

    try:
        user = update.effective_user
        message = (
            "📩 DEMANN SIPÒ WEDX AI\n\n"
            f"Non: {user.full_name}\n"
            f"Username: @{user.username or 'Pa disponib'}\n"
            f"ID: {user.id}\n"
            f"Mesaj: {update.message.text or 'Pa gen mesaj'}"
        )
        await context.bot.send_message(
            chat_id=int(ADMIN_ID),
            text=message
        )
    except Exception:
        logger.exception("Could not notify admin")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    if not GROQ_API_KEY:
        await update.message.reply_text(
            "Asistan an poko konfigire. Tanpri eseye ankò pita."
        )
        return

    user_id = update.effective_user.id
    question = update.message.text.strip()

    history = histories.setdefault(user_id, [])
    history.append({"role": "user", "content": question})
    history[:] = history[-MAX_MESSAGES:]

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ] + history

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing"
    )

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": MODEL,
                    "messages": messages,
                    "max_completion_tokens": 1000,
                },
            )

        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"].strip()

        history.append({"role": "assistant", "content": answer})
        history[:] = history[-MAX_MESSAGES:]

        # Telegram messages have a maximum length.
        for start_index in range(0, len(answer), 4000):
            await update.message.reply_text(
                answer[start_index:start_index + 4000]
            )

    except httpx.HTTPStatusError as error:
        logger.error("Groq API error: %s", error.response.text)
        await update.message.reply_text(
            "Mwen gen yon pwoblèm pou m reponn kounye a. "
            "Tanpri eseye ankò pita."
        )
    except Exception:
        logger.exception("Unexpected bot error")
        await update.message.reply_text(
            "Yon erè rive. Tanpri eseye ankò."
        )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing")

    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("support", contact_support))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    logger.info("WEDX AI SUPPORT is starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
