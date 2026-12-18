import json, monti, ssl
import os, sqlite3, secrets, re, smtplib
from contextlib import closing
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import Flask, request, jsonify, render_template, abort, redirect, session, g

app = Flask(__name__)


@app.before_request
def page_security():
    g.nonce = secrets.token_urlsafe(24)



app.config.update(SESSION_COOKIE_SECURE=os.getenv("CRM_HTTPS") == "1", MAX_CONTENT_LENGTH=65536, SESSION_COOKIE_SAMESITE="Strict",
                  SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32))
GMAIL_USER = "jaquetrodrigo15@gmail.com"
GMAIL_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
STAGES = ["Nueva", "En contacto", "Propuesta", "Ganada", "Perdida"]
os.makedirs(app.instance_path, exist_ok=True)


def database():
    db = sqlite3.connect(os.getenv("CRM_DB") or os.path.join(app.instance_path, "crm.sqlite"))
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS leads(
        id INTEGER PRIMARY KEY, fecha TEXT DEFAULT CURRENT_TIMESTAMP,
        nombre TEXT, email TEXT, telefono TEXT, mensaje TEXT,
        estado TEXT DEFAULT 'Nueva', notas TEXT DEFAULT '')""")
    db.execute("""CREATE TABLE IF NOT EXISTS conversations(
        lead INTEGER PRIMARY KEY, body TEXT NOT NULL)""")
    return db


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/contact")
def contact():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or any(not isinstance(v, str) for v in data.values()):
        abort(400)
    nombre, email, telefono, mensaje = [data.get(k, "").strip() for k in
                                        ("nombre", "email", "telefono", "mensaje")]
    if (not nombre or not mensaje or len(nombre)>100 or len(mensaje)>2200
            or len(telefono)>40 or len(email)>254 or any(c in nombre+telefono for c in "\r\n")
            or not re.fullmatch(r"[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", email)):
        return jsonify(ok=False, error="Revisá el nombre, el correo y la consulta."), 400
    if not monti.allow(("contact", request.remote_addr), limit=5):
        return jsonify(ok=False, error="Esperá un minuto antes de enviar otra consulta."), 429
    with closing(database()) as db, db:
        cursor = db.execute("INSERT INTO leads(nombre,email,telefono,mensaje) VALUES(?,?,?,?)",
                   (nombre,email,telefono,mensaje))
        if data.get("consent") == "yes" and data.get("conversation", "").strip():
            db.execute("INSERT INTO conversations VALUES(?,?)",
                       (cursor.lastrowid, data["conversation"][:6000]))
    if GMAIL_PASSWORD:
        notify(nombre,email,telefono,mensaje)
    return jsonify(ok=True)


def notify(nombre,email,telefono,mensaje):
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
Hola,

Gracias por contactarme. Recibí tu mensaje y te voy a responder a la brevedad.

Mientras tanto, podés escribirme directamente por WhatsApp:
https://wa.me/5493755289382

Saludos,
Rodrigo Jaquet
Montaña Lab | Oberá, Misiones
"""
    prospect_msg = MIMEText(prospect_body, "plain", "utf-8")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=6) as server:
            server.starttls(context=ssl.create_default_context())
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


    except Exception:
        app.logger.warning("Consulta guardada. Falló el aviso por correo.")


@app.route("/api/chat", methods=["GET", "POST"])
def chat():
    with closing(database()) as db:
        cfg = monti.config(db)
    if request.method == "GET":
        return jsonify(questions=[q for q, _ in monti.pairs(cfg)][:5])
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("message"), str):
        abort(400)
    question = data["message"].strip()
    if not 1 <= len(question) <= 500:
        abort(400)
    if not monti.allow(request.remote_addr):
        return jsonify(reply="Esperá un minuto antes de volver a escribir."), 429
    return jsonify(monti.answer(cfg, question, monti.history(data.get("history"))))


@app.after_request
def private(response):
    response.headers.update({
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    })
    if response.mimetype == "text/html":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'; "
            f"script-src 'nonce-{g.get('nonce', '')}'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com"
        )
    if request.path.startswith(("/crm", "/api/")):
        response.headers.update({"Cache-Control":"no-store", "X-Frame-Options":"DENY"})
    return response


@app.route("/crm/monti", methods=["GET","POST"])
@app.route("/crm", methods=["GET","POST"])
def crm():
    local = bool(app.config.get("LOCAL_DESKTOP"))
    password = app.config["LOCAL_PASSWORD"] if local else os.getenv("CRM_PASSWORD")
    auth = request.authorization
    if not password:
        abort(404)
    if (not auth or auth.type != "basic" or auth.username != "admin" or not secrets.compare_digest(
            (auth.password or "").encode(), password.encode())):
        if auth and not monti.allow(("login", request.remote_addr), limit=8):
            return "Esperá un minuto antes de volver a ingresar.", 429
        return "Acceso privado", 401, {"WWW-Authenticate": 'Basic realm="Montana Lab"'}
    token = session.setdefault("csrf", secrets.token_hex(24))
    if request.path == "/crm/monti":
        with closing(database()) as db, db:
            draft = monti.config(db, "draft")
            live = monti.config(db)
            if request.method == "POST":
                if request.form.get("token") != token:
                    abort(403)
                if request.form.get("action") == "key":
                    if not local:
                        abort(403)
                    key = request.form.get("api_key","").strip()
                    if not key:
                        os.environ.pop("GEMINI_API_KEY",None)
                        return jsonify(message="Gemini desconectado. Siguen disponibles las respuestas rápidas.")
                    if not re.fullmatch(r"[A-Za-z0-9_.-]{15,512}",key):
                        return jsonify(error="Revisá la clave que copiaste de AI Studio."),400
                    os.environ["GEMINI_API_KEY"]=key
                    return jsonify(message="Clave cargada en memoria. Probá una pregunta con Gemini para verificarla.")
                draft = {key: request.form.get(key, "").strip() for key in monti.DEFAULT}
                if not monti.valid(draft) or sum(map(len,draft.values())) > 12000:
                    return jsonify(error="Revisá las preguntas y respuestas. Usá una por línea con el separador | y completá todos los campos."), 400
                action = request.form.get("action")
                if action == "test":
                    q = request.form.get("question", "").strip()[:500]
                    if not q:
                        return jsonify(error="Escribí una pregunta para probar."), 400
                    return jsonify(monti.answer(draft, q, force=request.form.get("force") == "on"))
                if action not in ("save", "publish"):
                    abort(400)
                for slot in (["draft","live"] if action == "publish" else ["draft"]):
                    db.execute("INSERT OR REPLACE INTO monti VALUES(?,?)", (slot,json.dumps(draft)))
                return jsonify(message="Publicado en la landing." if action=="publish" else "Borrador guardado.")
        return render_template("monti.html", cfg=draft, token=token, local=local, pending=draft!=live,
                               model=monti.MODEL, configured=bool(os.getenv("GEMINI_API_KEY")))
    with closing(database()) as db, db:
        if request.method == "POST":
            if request.form.get("token") != token or request.form.get("estado") not in STAGES:
                abort(403)
            db.execute("UPDATE leads SET estado=?, notas=? WHERE id=?",
                       (request.form["estado"], request.form["notas"][:3000],request.form["id"]))
            return redirect("/crm#fila"+str(int(request.form["id"])))
        rows = db.execute("SELECT leads.*, conversations.body FROM leads LEFT JOIN conversations ON lead=id ORDER BY id DESC").fetchall()
    return render_template("crm.html", rows=rows, stages=STAGES, token=token), 200, {
        "Cache-Control":"no-store", "X-Frame-Options":"DENY"}


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT",5000)))
