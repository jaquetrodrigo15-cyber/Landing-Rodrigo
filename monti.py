"""Configuración pública de MONTI. Nunca incluye fichas ni notas del CRM."""
import json
import os
import re
import time
import unicodedata
import urllib.request
from threading import Lock

DEFAULT = {
    "guide": "Hablá de vos, en español argentino. Hacé una pregunta por vez. Si quieren presupuesto, ofrecé el botón Pedir propuesta.",
    "knowledge": "Montaña Lab está en Oberá, Misiones. Creamos páginas web, automatizaciones con IA y software a medida. Primero hacemos un diagnóstico, luego una propuesta y finalmente la implementación.",
    "faq": """¿Qué servicios ofrecen? | Hacemos sitios web, automatizaciones con IA y software a medida. ¿Qué tarea te gustaría simplificar?
¿Cuánto cuesta? | El presupuesto depende del alcance. Tocá Pedir propuesta y contanos qué necesitás.
¿Cómo los contacto? | Podés escribirnos por WhatsApp o dejar tu correo en Pedir propuesta.
¿Hacen páginas web? | Sí, armamos páginas para captar consultas, vender servicios o recibir turnos. ¿Cuál sería tu objetivo?"""
}
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
lock = Lock()
hits = {}


def allow(ip):
    now = time.monotonic()
    with lock:
        if len(hits) > 2000:
            for key in list(hits):
                if hits[key][0] <= now:
                    del hits[key]
        end, count = hits.get(ip, (0, 0))
        if end <= now:
            end, count = now + 60, 0
        hits[ip] = end, count + 1
        return count < 15


def config(db, slot="live"):
    db.execute("CREATE TABLE IF NOT EXISTS monti(slot TEXT PRIMARY KEY, body TEXT)")
    row = db.execute("SELECT body FROM monti WHERE slot=?", (slot,)).fetchone()
    if row:
        return json.loads(row[0])
    return DEFAULT if slot == "live" else config(db)


def pairs(cfg):
    return [tuple(v.strip() for v in line.split("|", 1))
            for line in cfg["faq"].splitlines() if line.strip()]


def valid(cfg):
    return (all(cfg.values()) and all(len(row) == 2 and all(row) and len(row[0]) <= 250
            and len(row[1]) <= 750 for row in pairs(cfg)) and bool(pairs(cfg)))


def normalized(s):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFD", s.lower()))


def history(raw):
    if not isinstance(raw, list):
        return []
    return [s.strip()[:750] for s in raw[-6:] if isinstance(s, str) and s.strip()]


def answer(cfg, question, previous=(), force=False):
    for key, value in pairs(cfg):
        if not force and normalized(key) == normalized(question):
            return dict(reply=value, source="Respuesta rápida")
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        instruction = (
            "Sos MONTI, asistente de Montaña Lab. Respondé en hasta 65 palabras. "
            "Usá solo la información comercial de esta guía. Nunca inventes precios, plazos "
            "ni confirmes operaciones. No pidas datos sensibles. No tenés acceso al CRM. "
            "Si falta información derivá al formulario o WhatsApp.\n" +
            "\n".join(cfg.values()))
        turns = [{"role": "user" if i % 2 == 0 else "model", "parts": [{"text": s}]}
                 for i, s in enumerate(previous)] if len(previous) % 2 == 0 else []
        turns.append({"role": "user", "parts": [{"text": question}]})
        payload = {"systemInstruction": {"parts": [{"text": instruction}]}, "contents": turns,
                   "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1024}}
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                data=json.dumps(payload).encode(), headers={
                    "Content-Type": "application/json", "x-goog-api-key": api_key})
            with urllib.request.urlopen(req, timeout=12) as response:
                parts = json.load(response)["candidates"][0]["content"]["parts"]
            reply = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if reply:
                return dict(reply=reply[:750], source="Gemini")
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            pass
    return dict(reply="Ahora puedo responder las preguntas rápidas. Para otra consulta, tocá Pedir propuesta o escribinos por WhatsApp.",
                source="Gemini sin conexión" if api_key else "Sin clave de Gemini")

