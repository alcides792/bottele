import time
import json
import threading
import os
import logging
from collections import defaultdict, deque
from flask import Flask, render_template_string, send_file
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters, CallbackQueryHandler

# Configuração de Log para o Console
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ---------- CONFIGURAÇÃO (AJUSTE AQUI) ----------
# Seu Token
TOKEN = "8529776896:AAF4O-075akrw12MIiNfk0iaxrX06vJ3gow"
# ID do seu canal privado (DEVE começar com -100 e ser o ID numérico)
CANAL_ID = -1003255830191 # SEU CANAL REAL
LOG_FILE = "recent_messages.json"
MAX_LOG = 200        # Quantas mensagens salvar no painel

# Configuração Anti-spam
SPAM_WINDOW = 20       # Segundos
SPAM_LIMIT = 5         # Mensagens permitidas no window

# Arquivos Locais (MANDATÓRIO: CRIE ESTES ARQUIVOS NA MESMA PASTA)
AUDIO_VOZ_PATH = 'exemplo.mp3'          # Áudio para o comando /voz
START_IMAGE_PATH = './start_image.jpg' # Imagem para a mensagem de /start

# --- NOVAS IMAGENS DOS PACOTES ---
BRONZE_IMAGE_PATH = './bronze_pkg.png' # Imagem para o Pacote Bronze (image1)
DIAMANTE_IMAGE_PATH = './image2.png'   # Imagem para o Pacote Diamante
VIP_SEMANAL_IMAGE_PATH = './image4.png' # Imagem para o VIP Semanal
VIP_MENSAL_IMAGE_PATH = './image5.png'   # Imagem para o VIP Mensal
VIP_VITALICIO_IMAGE_PATH = './image6.png' # Imagem para o VIP Vitalício

AUDIO_PIX_PATH = './pix.mp3'            # Áudio com instruções Pix (Geral)
AUDIO_EXPLICACAO_PATH = './explicacao.mp3' # Áudio de explicação (Geral)
AUDIO_EXPLICACAO2_PATH = './explicacao2.mp3' # Áudio de explicação 2 (Apenas Bronze)
AUDIO_DIAMANTE_PATH = './diamante.mp3' # Áudio de explicação Diamante
UPLOADED_IMAGE_PATH = './panel_image.png' # Imagem para o Painel Web (Já existe)

# Detalhes do PIX
PIX_DETAILS = (
    "NOME: Lauriana Januário Bartolomeu\n"
    "TIPO DE CHAVE: CPF\n"
    "CHAVI PIX: 04028886775"
)

# Link de Comprovante
COMPROVANTE_LINK = "https://t.me/lyraababe?start=Aqui%20esta%20o%20comprovante%20Lyra"

# Mapeamento de todas as chaves de callback para os caminhos das imagens
PACKAGE_IMAGE_MAP = {
    'bronze_pkg': BRONZE_IMAGE_PATH,
    'diamante_pkg': DIAMANTE_IMAGE_PATH,
    'vip_semanal': VIP_SEMANAL_IMAGE_PATH,
    'vip_mensal': VIP_MENSAL_IMAGE_PATH,
    'vip_vitalicio': VIP_VITALICIO_IMAGE_PATH,
}

# ---------- UTILS ----------
def append_log(entry: dict):
    """Adiciona uma entrada ao arquivo de log JSON."""
    try:
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            logs = []
            
        logs.insert(0, entry)
        logs = logs[:MAX_LOG]
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error("Erro ao salvar log: %s", e)

# Anti-spam tracker
user_messages = defaultdict(deque)  # user_id -> deque of timestamps

def is_spam(user_id: int) -> bool:
    """Verifica se o usuário está enviando spam."""
    now = time.time()
    dq = user_messages[user_id]
    while dq and now - dq[0] > SPAM_WINDOW:
        dq.popleft()
    dq.append(now)
    return len(dq) > SPAM_LIMIT

# ---------- FLUXO DE PAGAMENTO (FUNÇÃO AUXILIAR) ----------

async def send_payment_flow(context: ContextTypes.DEFAULT_TYPE, chat_id: int, package_name: str, package_callback: str):
    """Envia a sequência de mensagens de pagamento unificada."""
    
    # Determina o caminho da imagem para o pacote
    current_image_path = PACKAGE_IMAGE_MAP.get(package_callback)
    
    # --- Passo 0: Descrição do Pacote (BRONZE/DIAMANTE TÊM FLUXOS ESPECÍFICOS) ---
    
    if package_callback == 'bronze_pkg':
        # Texto específico do Bronze
        bronze_caption = (
            "💋 Amor, você escolheu o meu Pacote Bronze… perfeito para quem quer sentir um gostinho do meu universo mais íntimo 😘\n\n"
            "📸 40 fotos quentes\n"
            "🎥 20 vídeos exclusivos\n"
            "🔄 Atualizações semanais."
        )
        
        # Envio da foto Bronze + Mensagem de boas-vindas
        if os.path.exists(current_image_path):
            await context.bot.send_photo(
                chat_id=chat_id, 
                photo=open(current_image_path, 'rb'),
                caption=bronze_caption
            )
        else:
            await context.bot.send_message(chat_id=chat_id, text=f"💋 Você escolheu o Pacote Bronze. DETALHES:\n{bronze_caption}")
        
        # O fluxo do Bronze
        
        # Audio Pix (1)
        if os.path.exists(AUDIO_PIX_PATH):
            await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_PIX_PATH, 'rb'))
        
        # Chave Pix (2)
        await context.bot.send_message(chat_id=chat_id, text=PIX_DETAILS, parse_mode='Markdown')
        
        # Mensagem de comprovante (3 - DIFERENTE DO GERAL)
        await context.bot.send_message(chat_id=chat_id, text="Para liberar seu acesso, envie o comprovante do pagamento aqui no chat 💕")
        
        # Audio Explicacao 2 (4)
        if os.path.exists(AUDIO_EXPLICACAO2_PATH):
            await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_EXPLICACAO2_PATH, 'rb'))
        else:
            logging.warning(f"Audio '{AUDIO_EXPLICACAO2_PATH}' não encontrado. Pulando envio.")

        # Link de Confirmação (5)
        await context.bot.send_message(chat_id=chat_id, text=COMPROVANTE_LINK)
        
        return # Termina o fluxo específico do Bronze

    elif package_callback == 'diamante_pkg':
        
        # Texto específico do Diamante
        diamante_caption = (
            "Uau, amor… você tem bom gosto 😏💕\n\n"
            "O Pacote Diamante é o meu mais completo — feito para quem quer me ver sem limites 😈💋.\n\n"
            "📸 75 fotos extremamente quentes\n"
            "🎥 50 vídeos exclusivos e íntimos\n"
            "🔄 Atualizações semanais\n"
            "🔥 Conteúdos que não posto em lugar nenhum"
        )
        
        # 1. Envio da foto Diamante + Mensagem de descrição
        if os.path.exists(current_image_path):
            await context.bot.send_photo(
                chat_id=chat_id, 
                photo=open(current_image_path, 'rb'),
                caption=diamante_caption
            )
        else:
            # Fallback para apenas texto
            await context.bot.send_message(chat_id=chat_id, text=diamante_caption)
        
        # 2. Audio Pix (Adicionado para iniciar o fluxo de pagamento)
        if os.path.exists(AUDIO_PIX_PATH):
            await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_PIX_PATH, 'rb'))
        else:
             logging.warning(f"Audio '{AUDIO_PIX_PATH}' não encontrado. Pulando envio (Diamante).")
        
        # 3. Chave Pix (ADICIONADO)
        await context.bot.send_message(chat_id=chat_id, text=PIX_DETAILS, parse_mode='Markdown')

        # 4. Audio Diamante (Áudio de explicação/venda)
        if os.path.exists(AUDIO_DIAMANTE_PATH):
            await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_DIAMANTE_PATH, 'rb'))
        else:
            logging.warning(f"Audio '{AUDIO_DIAMANTE_PATH}' não encontrado. Pulando envio (Diamante).")
            
        # 5. Mensagem Comprovante (ADICIONADO)
        await context.bot.send_message(chat_id=chat_id, text="u comprovante mande pra mim nesta conta a baixo 👇🏻👇🏻 para eu aprovar e liberar u acesso du conteudo")
        
        # 6. Link de Confirmação
        await context.bot.send_message(chat_id=chat_id, text=COMPROVANTE_LINK)
        
        return # Termina o fluxo específico do Diamante
        
    # --- Início do Fluxo de Pagamento GERAL (Para VIPs) ---
    
    # Mensagem de Confirmação (Geral)
    confirmation_message = (
        f"💋 Perfeito, amor!\nVocê escolheu o pacote **{package_name}** 😍\n"
        "Vou te enviar as instruções de pagamento e, assim que confirmado, você terá acesso imediato ao conteúdo 🔥"
    )
    
    # Envia a Imagem do Pacote VIP + Mensagem de Confirmação
    if os.path.exists(current_image_path):
        await context.bot.send_photo(
            chat_id=chat_id, 
            photo=open(current_image_path, 'rb'), 
            caption=confirmation_message, 
            parse_mode='Markdown'
        )
    else:
        # Fallback para apenas texto
        await context.bot.send_message(chat_id=chat_id, text=confirmation_message, parse_mode='Markdown')

    # Audio Pix
    if os.path.exists(AUDIO_PIX_PATH):
        await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_PIX_PATH, 'rb'))
    else:
        logging.warning(f"Audio '{AUDIO_PIX_PATH}' não encontrado. Pulando envio.")

    # Chave Pix
    await context.bot.send_message(chat_id=chat_id, text=PIX_DETAILS, parse_mode='Markdown')
    
    # Audio Explicacao
    if os.path.exists(AUDIO_EXPLICACAO_PATH):
        await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_EXPLICACAO_PATH, 'rb'))
    else:
        logging.warning(f"Audio '{AUDIO_EXPLICACAO_PATH}' não encontrado. Pulando envio.")

    # Mensagem Comprovante
    await context.bot.send_message(chat_id=chat_id, text="u comprovante mande pra mim nesta conta a baixo 👇🏻👇🏻 para eu aprovar e liberar u acesso du conteudo")
    
    # Link de Confirmação
    await context.bot.send_message(chat_id=chat_id, text=COMPROVANTE_LINK)


# ---------- BOT HANDLERS ----------

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Responde ao /start e exibe o menu principal de pacotes."""
    user = update.effective_user
    
    # Botões Principais
    keyboard = [
        [InlineKeyboardButton("PACOTE BRONZE -40 fotos e 20 vídeos. 30R$", callback_data='bronze_pkg')],
        [InlineKeyboardButton("PACOTE DIAMANTE - 75 fotos e 50 vídeos. 55R$", callback_data='diamante_pkg')],
        [InlineKeyboardButton("🌟 ASSINATURA MENSAL CANAL VIP", callback_data='vip_menu')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Mensagem com Foto e Texto Inicial
    message = "💌 Olá, amor!\nVi que você está interessado nos meus conteúdos exclusivos 😘\nSelecione um dos pacotes abaixo para começar a se deliciar 🔥"
    
    if os.path.exists(START_IMAGE_PATH):
        try:
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=open(START_IMAGE_PATH, 'rb'),
                caption=message,
                reply_markup=reply_markup
            )
        except Exception as e:
            logging.error(f"Erro ao enviar foto no /start: {e}")
            await update.message.reply_text(message, reply_markup=reply_markup)
    else:
        logging.warning(f"Imagem '{START_IMAGE_PATH}' não encontrada. Enviando apenas texto.")
        await update.message.reply_text(message, reply_markup=reply_markup)
    
    # Notificar o canal
    text = f"🔔 /start recebido\nUser: @{user.username if user.username else user.id}\nNome: {user.full_name}"
    await context.bot.send_message(chat_id=CANAL_ID, text=text)
    append_log({"type":"start","user":user.username or str(user.id),"text":"/start - Menu Principal","time":int(time.time())})


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Trata cliques em botões inline (Menu Principal, Menu VIP e Finalização)."""
    query = update.callback_query
    user = query.from_user
    data = query.data
    chat_id = update.effective_chat.id
    
    await query.answer()
    
    package_names = {
        'bronze_pkg': 'Pacote BRONZE',
        'diamante_pkg': 'Pacote DIAMANTE',
        'vip_semanal': 'VIP Semanal',
        'vip_mensal': 'VIP Mensal',
        'vip_vitalicio': 'VIP Vitalício'
    }

    if data == 'vip_menu':
        # --- Abre o Menu VIP ---
        vip_keyboard = [
            [InlineKeyboardButton("VIP Semanal - 20R$", callback_data="vip_semanal")],
            [InlineKeyboardButton("VIP Mensal - 45R$", callback_data="vip_mensal")],
            [InlineKeyboardButton("VIP Vitalício - 95R$", callback_data="vip_vitalicio")]
        ]
        vip_reply_markup = InlineKeyboardMarkup(vip_keyboard)

        message = "💖 Escolha seu plano VIP e tenha acesso ilimitado ao meu canal e galeria: Cada opção te dá uma experiência exclusiva 🔥"
        
        # Edita a mensagem anterior para mostrar o novo menu
        # Nota: O Telegram permite editar caption (texto) e reply_markup (botões)
        await query.edit_message_caption(caption=message, reply_markup=vip_reply_markup)
        
        append_log({"type":"callback","user":user.username or str(user.id),"text":"Acessou Menu VIP","time":int(time.time())})

    elif data in package_names:
        # --- Inicia o Fluxo de Pagamento ---
        package_name = package_names[data]
        
        # Remove os botões anteriores (edita a mensagem)
        await query.edit_message_caption(caption=f"✅ Opção escolhida: {package_name}. Enviando as instruções de pagamento...", reply_markup=None)

        # Envia a notificação para o canal
        forward_text = (
            f"💰 LEAD ESCOLHEU PACOTE!\n"
            f"👤 @{user.username if user.username else user.full_name} (id:{user.id})\n"
            f"✅ Escolheu: **{package_name}**"
        )
        await context.bot.send_message(chat_id=CANAL_ID, text=forward_text, parse_mode='Markdown')
        
        # Dispara o fluxo de pagamento
        await send_payment_flow(context, chat_id, package_name, data)
        
        append_log({"type":"venda","user":user.username or str(user.id),"text":f"Finalizou compra: {package_name}","time":int(time.time())})

# --- OUTROS HANDLERS (mantidos do código anterior) ---

async def enviar_voz_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Envia o arquivo como uma Mensagem de Voz (gravada) usando send_voice."""
    chat_id = update.effective_chat.id
    if not os.path.exists(AUDIO_VOZ_PATH):
        logging.error(f"Arquivo de voz '{AUDIO_VOZ_PATH}' não encontrado.")
        await context.bot.send_message(chat_id=chat_id, text=f"Erro: O arquivo '{AUDIO_VOZ_PATH}' não foi encontrado no servidor.")
        return
    try:
        await context.bot.send_voice(chat_id=chat_id, voice=open(AUDIO_VOZ_PATH, 'rb'))
        append_log({"type":"voz","user":update.effective_user.username or str(update.effective_user.id),"text":"/voz enviado","time":int(time.time())})
    except Exception as e:
        logging.error(f"Erro ao enviar a Mensagem de Voz: {e}")
        await context.bot.send_message(chat_id=chat_id, text="Ocorreu um erro ao tentar enviar o arquivo.")

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Trata mensagens de texto, responde automaticamente e encaminha para o canal."""
    user = update.effective_user
    uid = user.id
    if is_spam(uid):
        await update.message.reply_text("⏳ Aguenta um segundinho, amor — estou ocupada. Tenta de novo daqui a pouco.")
        append_log({"type":"spam","user":user.username or str(uid),"text":update.message.text,"time":int(time.time())})
        return

    text = update.message.text or ""
    
    # Resposta padrão
    await update.message.reply_text("💬 Recebi sua mensagem! O seu gestor/a já vai te responder.")
    
    # Encaminhar/copiar para o canal
    try:
        forward_text = (
            f"📩 NOVA MENSAGEM DO LEAD\n"
            f"👤 @{user.username if user.username else user.full_name} (id:{uid})\n"
            f"💬 {text}"
        )
        await context.bot.send_message(chat_id=CANAL_ID, text=forward_text)
    except Exception as e:
        print("Erro ao enviar texto ao canal:", e)

    append_log({"type":"text","user":user.username or str(uid),"text":text,"time":int(time.time())})

async def handle_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Trata mensagens de mídia e encaminha a mensagem original para o canal."""
    user = update.effective_user
    uid = user.id
    if is_spam(uid):
        await update.message.reply_text("⏳ Muito rápido, tenta daqui a pouco.")
        append_log({"type":"spam","user":user.username or str(uid),"text":"<media>","time":int(time.time())})
        return
    await update.message.reply_text("📎 Recebi seu arquivo! Vou te responder em breve.")
    try:
        await context.bot.forward_message(chat_id=CANAL_ID, from_chat_id=update.effective_chat.id, message_id=update.message.message_id)
    except Exception as e:
        print("Erro ao forward media:", e)
        try:
            await context.bot.send_message(chat_id=CANAL_ID, text=f"📎 Arquivo de @{user.username if user.username else user.full_name} (não foi possível encaminhar): verificar.")
        except Exception as e2:
            print("Erro fallback:", e2)
    append_log({"type":"media","user":user.username or str(uid),"text":"<media forwarded>","time":int(time.time())})

# ---------- CONFIGURAÇÃO DO PAINEL WEB (Flask) e UTILS COMPLETAS ----------
WEB_TEMPLATE = """
<!doctype html>
<title>Painel de Leads - Lyra</title>
<style>
body{font-family:Arial,Helvetica,sans-serif;background:#111;color:#eee;padding:14px}
.card{background:#1b1b1b;padding:12px;margin:10px 0;border-radius:8px}
.header{display:flex;align-items:center;gap:12px}
.header img{height:64px;border-radius:8px}
.small{color:#aaa;font-size:13px}
</style>
<h1>Painel de Leads</h1>
<p class=small>Últimas mensagens (local)</p>

<div class="card">
    <div class="header">
        <!-- Imagem de placeholder/branding -->
        <img src="/uploaded_image">
        <div>
            <strong>Imagem de Painel</strong><br>
            <span class="small">Arquivo em: {{ image_path }}</span>
        </div>
    </div>
</div>

{% for it in logs %}
    <div class="card">
        <div><strong>{{it.type|upper}}</strong> — <span class="small">{{it.time}}</span></div>
        <div class="small">User: {{it.user}}</div>
        <div style="margin-top:6px">{{it.text}}</div>
    </div>
{% else %}
    <div class="card">Sem mensagens.</div>
{% endfor %}
"""

def run_web():
    """Inicializa e roda o servidor Flask para o painel de leads."""
    flask_app = Flask("lyra_panel")

    @flask_app.route("/")
    def index():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            logs = []
        for x in logs:
            x["time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(x.get("time",0)))
        return render_template_string(WEB_TEMPLATE, logs=logs, image_path=UPLOADED_IMAGE_PATH)

    @flask_app.route("/uploaded_image")
    def uploaded_image():
        """Entrega o arquivo local da imagem para o navegador."""
        return send_file(UPLOADED_IMAGE_PATH)

    print("🌐 Painel Web rodando em http://0.0.0.0:5000")
    flask_app.run(host="0.0.0.0", port=5000, debug=False)


# ---------- START THREADS ----------
def run_bot():
    """Configura e inicia o bot do Telegram."""
    app = ApplicationBuilder().token(TOKEN).build()

    # Handlers de Comandos
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("voz", enviar_voz_cmd))

    # Handlers de Mensagens
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text))
    app.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO | filters.AUDIO | filters.VOICE | filters.Document.ALL, handle_media))
    
    # Handler para cliques em botões
    app.add_handler(CallbackQueryHandler(handle_callback))  

    print("🤖 Bot rodando...")
    app.run_polling()

if __name__ == "__main__":
    t = threading.Thread(target=run_web, daemon=True)
    t.start()
    
    run_bot()