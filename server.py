"""
Servidor Flask para la Landing Page de Rodrigo Jaquet.
Levanta la página en http://localhost:5000 y maneja el envío de mails del formulario de contacto.
"""

import os
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# ── Configuración ──────────────────────────────────────────────────────────
# Para que el envío de mails funcione, necesitás una App Password de Gmail.
# 1. Activá la verificación en 2 pasos en tu cuenta de Google
# 2. Andá a https://myaccount.google.com/apppasswords
# 3. Generá una contraseña para "Correo" y "Otra (nombre personalizado)"
# 4. Seteala como variable de entorno: $env:GMAIL_APP_PASSWORD = "tu-clave"
#    O reemplazá el valor abajo directamente.

GMAIL_USER = "jaquetrodrigo15@gmail.com"
GMAIL_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# ── Rutas ──────────────────────────────────────────────────────────────────


@app.route("/")
def index():
    """Sirve la landing page principal."""
    return render_template("index.html")


@app.route("/api/contact", methods=["POST"])
def contact():
    """
    Recibe los datos del formulario de contacto y los envía por email.
    Espera JSON: { "nombre": str, "email": str, "telefono": str, "mensaje": str }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"ok": False, "error": "Datos inválidos"}), 400

    nombre = data.get("nombre", "").strip()
    email = data.get("email", "").strip()
    telefono = data.get("telefono", "").strip()
    mensaje = data.get("mensaje", "").strip()

    if not nombre or not email or not mensaje:
        return jsonify({"ok": False, "error": "Nombre, email y mensaje son obligatorios"}), 400

    if not GMAIL_PASSWORD:
        return jsonify({
            "ok": False,
            "error": "El servidor no tiene configurada la App Password de Gmail. Revisá server.py."
        }), 500

    now = datetime.now().strftime("%d/%m/%Y %H:%M")

    # ── Mail para Rodrigo (el dueño) ──────────────────────────────────
    owner_body = f"""\
Nuevo contacto desde la landing page:

Nombre: {nombre}
Email: {email}
Teléfono: {telefono or 'No especificado'}
Fecha: {now}

Mensaje:
{mensaje}
"""
    owner_msg = MIMEText(owner_body, "plain", "utf-8")

    # ── Mail de confirmación para el prospecto ─────────────────────────
    prospect_body = f"""\
Hola {nombre},

Gracias por contactarme. Recibí tu mensaje y te voy a responder a la brevedad.

Esto fue lo que me enviaste:
"{mensaje}"

Mientras tanto, podés escribirme directamente por WhatsApp:
https://wa.me/5493755289382

Saludos,
Rodrigo Jaquet
Consultor de Marketing Digital | Oberá, Misiones
"""
    prospect_msg = MIMEText(prospect_body, "plain", "utf-8")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(GMAIL_USER, GMAIL_PASSWORD)

            # Mail para Rodrigo
            owner_mime = MIMEMultipart()
            owner_mime["From"] = GMAIL_USER
            owner_mime["To"] = GMAIL_USER
            owner_mime["Subject"] = f"Nuevo contacto de {nombre} — Landing Page"
            owner_mime.attach(owner_msg)
            server.send_message(owner_mime)

            # Mail de confirmación para el prospecto
            prospect_mime = MIMEMultipart()
            prospect_mime["From"] = GMAIL_USER
            prospect_mime["To"] = email
            prospect_mime["Subject"] = "Recibí tu consulta — Rodrigo Jaquet"
            prospect_mime.attach(prospect_msg)
            server.send_message(prospect_mime)

        return jsonify({"ok": True, "message": "Mensaje enviado correctamente. Revisá tu correo."})

    except smtplib.SMTPAuthenticationError:
        return jsonify({
            "ok": False,
            "error": "Error de autenticación con Gmail. Revisá la App Password."
        }), 500
    except Exception as e:
        return jsonify({"ok": False, "error": f"Error al enviar: {str(e)}"}), 500


@app.route("/api/chat", methods=["POST"])
def chat():
    """
    Proxy para el chatbot de Gemini. La API key va del lado del servidor,
    así no queda expuesta en el frontend.
    """
    data = request.get_json(silent=True)
    if not data or "message" not in data:
        return jsonify({"ok": False, "error": "Falta el mensaje"}), 400

    gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
    if not gemini_api_key:
        return jsonify({
            "reply":
            "El chatbot no está configurado todavía. Escribime directamente por WhatsApp y te respondo en minutos."
        })

    import urllib.request
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_api_key}"

    system_prompt = (
        "Eres el asistente virtual experto en ventas de Rodrigo Jaquet, un consultor de "
        "Marketing Digital de Oberá, Misiones, Argentina. Tu objetivo es ayudar a los "
        "prospectos que están leyendo su propuesta comercial y convencerlos de agendar una "
        "reunión. Servicio Base: $400 USD/mes (contrato 3 meses). Incluye Landing Page, "
        "Meta Ads y medición. Bono por Resultados si se cumple meta de ventas. Módulos "
        "Extra: Automatización n8n, Flujos de trabajo, Contenido Orgánico, Chatbots 24/7. "
        "Sé amable, conciso (1-2 párrafos máximo), persuasivo. Hablá en español argentino "
        "pero profesional. Tu objetivo final es invitarlos a agendar una reunión gratis.")

    payload = {
        "contents": [{
            "role": "user",
            "parts": [{"text": data["message"]}]
        }],
        "systemInstruction": {
            "parts": [{"text": system_prompt}]
        }
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))

        reply = (result.get("candidates", [{}])[0]
                 .get("content", {})
                 .get("parts", [{}])[0]
                 .get("text", "Perdón, no pude procesar eso. ¿Reformulás la pregunta?"))

        return jsonify({"reply": reply})

    except Exception as e:
        print(f"Gemini API error: {e}")
        return jsonify({
            "reply":
            "Ups, tuve un problema de conexión. ¿Me repetís la pregunta? O escribime por WhatsApp."
        })


# ── Inicio ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    print("=" * 55)
    print("  Landing Page — Rodrigo Jaquet")
    print(f"  http://localhost:{port}")
    print("=" * 55)
    if not GMAIL_PASSWORD:
        print()
        print("  [!] GMAIL_APP_PASSWORD no esta configurada.")
        print("     El formulario de contacto NO va a funcionar.")
        print("     Seteala con: $env:GMAIL_APP_PASSWORD = 'tu-clave'")
        print()
    app.run(host="0.0.0.0", port=port, debug=debug)
