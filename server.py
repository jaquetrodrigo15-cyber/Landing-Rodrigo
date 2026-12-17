import os, sqlite3, secrets, re, smtplib
from contextlib import closing
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import Flask, request, jsonify, render_template, abort, redirect, session

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=16384, SESSION_COOKIE_SAMESITE="Strict",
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
    with closing(database()) as db, db:
        db.execute("INSERT INTO leads(nombre,email,telefono,mensaje) VALUES(?,?,?,?)",
                   (nombre,email,telefono,mensaje))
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
Hola {nombre},

Gracias por contactarme. Recibí tu mensaje y te voy a responder a la brevedad.

Esto fue lo que me enviaste:
"{mensaje}"

Mientras tanto, podés escribirme directamente por WhatsApp:
https://wa.me/5493755289382

Saludos,
Rodrigo Jaquet
Montaña Lab | Oberá, Misiones
"""
    prospect_msg = MIMEText(prospect_body, "plain", "utf-8")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=6) as server:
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


    except Exception:
        app.logger.warning("Consulta guardada. Falló el aviso por correo.")


@app.route("/crm", methods=["GET","POST"])
def crm():
    password = os.getenv("CRM_PASSWORD")
    auth = request.authorization
    if not password:
        abort(404)
    if not auth or auth.type != "basic" or auth.username != "admin" or not secrets.compare_digest(
            (auth.password or "").encode(), password.encode()):
        return "Acceso privado", 401, {"WWW-Authenticate": 'Basic realm="Montana Lab"'}
    token = session.setdefault("csrf", secrets.token_hex(24))
    with closing(database()) as db, db:
        if request.method == "POST":
            if request.form.get("token") != token or request.form.get("estado") not in STAGES:
                abort(403)
            db.execute("UPDATE leads SET estado=?, notas=? WHERE id=?",
                       (request.form["estado"], request.form["notas"][:3000],request.form["id"]))
            return redirect("/crm#fila"+str(int(request.form["id"])))
        rows = db.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    return render_template("crm.html", rows=rows, stages=STAGES, token=token), 200, {
        "Cache-Control":"no-store", "X-Frame-Options":"DENY"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT",5000)))
