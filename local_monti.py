"""Inicio privado del CRM de prueba en Windows."""
import os
import secrets
import webbrowser
import threading
from pathlib import Path
from flask import session, request, abort
from werkzeug.serving import make_server

os.environ["CRM_PASSWORD"] = secrets.token_hex(32)
os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ["GMAIL_APP_PASSWORD"] = ""
root = Path(os.environ.get("LOCALAPPDATA", ".")) / "MontanaLab"
root.mkdir(parents=True, exist_ok=True)
os.environ["CRM_DB"] = str(root / "pruebas.sqlite")
from server import app

app.config.update(LOCAL_DESKTOP=True, TRUSTED_HOSTS=["127.0.0.1"],
                  SESSION_COOKIE_NAME="monti_local")
ticket = secrets.token_urlsafe(32)
guard = threading.Lock()


@app.route("/abrir", methods=["GET", "POST"])
def login():
    global ticket
    if request.method == "GET":
        return """<!doctype html><meta charset="utf-8"><title>Montaña Lab</title>
        <p>Abriendo MONTI…</p><script>
        const code=location.hash.slice(1);history.replaceState(null,'','/abrir');
        fetch('/abrir',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({code})}).then(r=>{if(r.ok)location.replace('/crm/monti');
        else document.querySelector('p').textContent='Acceso vencido. Volvé a abrir MONTI desde el iniciador.'});
        </script>""", 200, {"Cache-Control":"no-store","Referrer-Policy":"no-referrer"}
    data=request.get_json(silent=True)
    with guard:
        if not ticket or not isinstance(data,dict) or not secrets.compare_digest(
                str(data.get("code","")).encode(),ticket.encode()):
            abort(403)
        ticket=None
        session.clear()
        session["desktop"]=True
    return "",204


if __name__=="__main__":
    http = make_server("127.0.0.1", 5087, app, threaded=True)
    print("MONTI  |  Prueba local en esta PC",flush=True)
    print("Deja esta ventana abierta. Al cerrarla se desconecta Gemini.",flush=True)
    print("CRM: http://127.0.0.1:5087/crm/monti",flush=True)
    webbrowser.open("http://127.0.0.1:5087/abrir#"+ticket)
    http.serve_forever()

