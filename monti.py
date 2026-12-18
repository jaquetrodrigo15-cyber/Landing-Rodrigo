"""Configuración pública de MONTI. Nunca incluye fichas ni notas del CRM."""
import json
import os
import re
import time
import unicodedata
import urllib.request
import urllib.error
from threading import Lock

DEFAULT = {
    "guide": "Hablá de vos, en español argentino. Explicá con un ejemplo concreto. Preguntá solo si necesitás aclarar algo. Dejá que el cliente decida cuándo avanzar.",
    "knowledge": """Montaña Lab, Oberá, Misiones. Diseñamos soluciones digitales a medida. Partimos del problema del cliente y de las herramientas que usa.
• Automatizaciones de procesos con o sin IA. Ejemplos posibles son conectar formularios con planillas o CRM, avisar al equipo de un pedido, clasificar consultas y generar recordatorios.
• Programas de gestión. Podemos organizar clientes, presupuestos, ventas, pedidos, turnos, stock, tareas y reportes según la operación.
• Páginas de venta de productos. Podemos presentar un producto, armar un catálogo o evaluar una tienda con carrito, pagos y envíos.
• Páginas de venta de servicios. Presentación de la oferta, consultas, solicitudes de presupuesto, reservas y seguimiento.
• Software a medida, integraciones y asistentes de IA. Un chatbot es una opción cuando sirve para resolver el problema. Para otras necesidades digitales, preguntá qué resultado buscan y ofrecé evaluar la viabilidad.
Los ejemplos son posibilidades de diseño. Confirmamos integraciones, costos y plazos después de revisar cada caso. Primero diagnóstico, luego propuesta e implementación.""",
    "faq": """¿Qué puedo automatizar? | Por ejemplo, cuando entra un pedido, podemos registrar los datos, avisarle al equipo y programar un recordatorio. ¿Qué tarea repetís a diario?
¿Cuánto cuesta? | El presupuesto depende de las funciones y las herramientas que haya que conectar. Una página de ventas con un botón de consulta y una tienda con pagos y stock requieren trabajos distintos.
¿Hacen programas de gestión? | Sí. Podemos reunir clientes, pedidos, ventas y stock en un sistema a medida. Por ejemplo, al confirmar una venta se puede actualizar el inventario y avisar si queda poca mercadería.
¿Puedo vender productos online? | Sí. Podemos crear desde una página para un producto hasta un catálogo o una tienda. Para definir el alcance conviene saber si querés recibir pedidos por WhatsApp o cobrar en la web.
¿Cómo vendo mis servicios? | Podemos armar una página que explique tu propuesta, responda dudas y permita pedir presupuesto o reservar un turno. También podemos conectar las consultas con el seguimiento comercial.
¿Qué servicios ofrecen? | Desarrollamos automatizaciones, sistemas de gestión, páginas de venta para productos y servicios, software a medida y asistentes de IA. Si tenés otra idea, contame qué querés resolver.
¿Cómo inicio un proyecto? | Tocá Pedir propuesta o escribinos por WhatsApp. Contanos qué necesitás resolver y revisamos juntos el alcance, los plazos y el presupuesto."""
}
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
lock = Lock()
hits = {}


def allow(ip, limit=15):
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
        return count < limit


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
            "Primero resolvé la duda sin pedir contacto. No cierres cada respuesta con una venta. Si falta un dato, decilo. Solo si quieren iniciar un proyecto, pedir un presupuesto o hablar con alguien, ofrecé Pedir propuesta o WhatsApp. El formulario crea la ficha al enviarse. El chat se adjunta solo con permiso.\n" +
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
        except urllib.error.HTTPError as error:
            if force:
                detail = {400:"Revisá la clave y la configuración del modelo.",
                          401:"La clave no es válida.", 403:"Revisá los permisos de la clave y el proyecto.",
                          404:"El modelo configurado no está disponible.",
                          429:"Revisá la cuota o esperá antes de volver a probar."}
                return dict(source=f"Google HTTP {error.code}", reply=detail.get(error.code,"Volvé a probar en unos minutos."))
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            pass
    if force:
        return dict(source="Sin conexión", reply="Revisá la conexión a internet o probá otra pregunta." if api_key else "Agregá una clave de Google AI Studio para probar Gemini.")
    return dict(reply="Ahora puedo responder las preguntas rápidas. Para otra consulta, tocá Pedir propuesta o escribinos por WhatsApp.",
                source="Gemini sin conexión" if api_key else "Sin clave de Gemini")

