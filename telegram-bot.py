#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
8BALL / Phantom - bot de Telegram para generar y vender llaves de API.

Novedades (pedido del dueno):
  * Al generar una llave el bot CREA AUTOMATICAMENTE el usuario y la
    contrasena del cliente (no hay que escribirlos a mano). El cliente solo
    elige el plan y la cantidad de dispositivos.
  * Se puede pedir la cantidad de dispositivos (dispositivos permitidos por llave).
  * Todo se guarda en keys.json (persistente): llave, usuario, contrasena,
    dispositivos, plan, fecha y estado.

Comandos:
  /start       - bienvenida + menu
  /generar     - generar una llave con usuario/contrasena automaticos
  /llaves      - ver planes disponibles (precio, stock, dias)
  /precios     - ver lista de precios
  /comprar     - comprar una llave (igual que /generar, con stock)
  /mis_llaves  - ver tus llaves (llave, usuario, contrasena, dispositivos)
  /estado      - resumen de ventas y stock
  /soporte     - contacto de soporte
  /free        - (solo admin) llave gratis sin descontar stock

Configuracion (variables de entorno):
  TELEGRAM_BOT_TOKEN  - token del bot (de @BotFather)
  ADMIN_ID / ADMIN_CHAT_ID - id numerico del admin (para /free)

Uso:  python3 telegram-bot.py     (solo libreria estandar)
"""

import json
import os
import random
import re
import string
import sys
import time
import urllib.request
from datetime import datetime, timedelta

# ---------- Configuracion ----------
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
ADMIN_ID = int(os.environ.get("ADMIN_ID", os.environ.get("ADMIN_CHAT_ID", "0")) or "0")
API = "https://api.telegram.org/bot" + BOT_TOKEN

DATA_FILE = os.environ.get("KEYS_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "keys.json"))

DISPOSITIVOS_DEFAULT = 3
DISPOSITIVOS_MIN = 1
DISPOSITIVOS_MAX = 20

# Catalogo de planes (stock, precio y duracion en dias)
PLANES = {
    "mensual":   {"nombre": "VANG Mensual",    "precio": 3.00,  "stock": 25, "dias": 30},
    "trimestre": {"nombre": "VANG Trimestral", "precio": 7.50,  "stock": 15, "dias": 90},
    "anual":     {"nombre": "VANG Anual",      "precio": 20.00, "stock": 10, "dias": 365},
}

# ---------- Persistencia ----------
def cargar_db():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            db = json.load(f)
    except Exception:
        db = {}
    db.setdefault("llaves", [])
    db.setdefault("stock", {k: p["stock"] for k, p in PLANES.items()})
    return db

DB = cargar_db()

def guardar_db():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(DB, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)

# ---------- Telegram helpers ----------
def call(method, **params):
    url = API + "/" + method
    data = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

def send(chat_id, text, reply_markup=None):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        params["reply_markup"] = reply_markup
    try:
        call("sendMessage", **params)
    except Exception as e:
        print("send error:", e)

def is_admin(chat_id):
    try:
        return ADMIN_ID != 0 and int(chat_id) == int(ADMIN_ID)
    except Exception:
        return False

def menu(chat_id):
    keyboard = [
        [{"text": "/generar Nueva llave"}, {"text": "/precios Precios"}],
        [{"text": "/comprar Comprar"}, {"text": "/mis_llaves Mis llaves"}],
        [{"text": "/estado Estado"}, {"text": "/soporte Soporte"}],
    ]
    if is_admin(chat_id):
        keyboard.insert(2, [{"text": "/free Llave gratis (admin)"}])
    return {"keyboard": keyboard, "resize_keyboard": True}

# ---------- Generadores automaticos ----------
def generar_llave():
    """Llave estilo VANG-XXXX-XXXX-XXXX."""
    bloques = ["".join(random.choices(string.ascii_uppercase + string.digits, k=4)) for _ in range(3)]
    return "VANG-" + "-".join(bloques)

def generar_usuario(plan_key, n):
    """Usuario automatico: v<plan><anio><seq>. Ej: v2026m-1001."""
    prefix = {"mensual": "m", "trimestre": "t", "anual": "a"}[plan_key]
    anio = datetime.now().year
    seq = 1000 + (n % 9000)
    return "v-{}{}-{}".format(prefix, anio, seq)

def generar_contrasena():
    """Contrasena automatica legible pero robusta: 4 palabras-corto + 2 digitos."""
    voc = ["nova", "rayo", "luna", "neo", "max", "kai", "lux", "sky", "zen", "oro"]
    a = random.choice(voc); b = random.choice(voc)
    num = "".join(random.choices(string.digits, k=2))
    return "{}-{}-{}".format(a, b, num)

def parse_dispositivos(texto, default=DISPOSITIVOS_DEFAULT):
    m = re.search(r"\d+", texto or "")
    if not m:
        return default, True
    n = int(m.group(0))
    n = max(DISPOSITIVOS_MIN, min(DISPOSITIVOS_MAX, n))
    return n, True

def crear_llave(chat_id, plan_key, dispositivos, gratis=False):
    p = PLANES.get(plan_key)
    if not p:
        return {"ok": False, "msg": "Plan no valido."}
    stock_key = plan_key
    if not gratis:
        if DB["stock"].get(stock_key, 0) <= 0:
            return {"ok": False, "msg": "Sin stock de *{}*. Prueba otro plan.".format(p["nombre"])}
        DB["stock"][stock_key] -= 1
    n = len(DB["llaves"]) + 1
    raw = str(chat_id).strip()
    base = int(raw) if raw.lstrip("-").isdigit() else 0
    usuario = generar_usuario(plan_key, abs(base) + n)
    registro = {
        "n": n,
        "llave": generar_llave(),
        "usuario": usuario,
        "contrasena": generar_contrasena(),
        "dispositivos": dispositivos,
        "plan": plan_key,
        "dias": p["dias"],
        "vencimiento": (datetime.now() + timedelta(days=p["dias"])).strftime("%Y-%m-%d"),
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "gratis": bool(gratis),
        "cliente": str(chat_id),
        "activa": True,
    }
    DB["llaves"].append(registro)
    guardar_db()
    return {"ok": True, "registro": registro, "plan": p, "gratis": gratis}

def tarjeta(reg, p=None):
    p = p or PLANES[reg["plan"]]
    tag = "\n(gratis/admin)" if reg.get("gratis") else ""
    return (
        "*LLAVE GENERADA*{tag}\n\n"
        "Llave: `{llave}`\n"
        "Usuario: `{usuario}`\n"
        "Contrasena: `{clave}`\n"
        "Dispositivos: *{disp}*\n"
        "Plan: *{nombre}* ({dias} dias, vence {vence})\n\n"
        "Pega la llave en el panel VANG para activar el menu."
    ).format(
        tag=tag, llave=reg["llave"], usuario=reg["usuario"], clave=reg["contrasena"],
        disp=reg["dispositivos"], nombre=p["nombre"], dias=reg["dias"], vence=reg["vencimiento"],
    )

def texto_precios():
    lines = ["*Precios VANG*\n"]
    for k, p in PLANES.items():
        lines.append("- *{}*: ${:.2f} USD / {} dias (stock: {})".format(
            p["nombre"], p["precio"], p["dias"], DB["stock"].get(k, 0)))
    lines.append("")
    lines.append("Cada llave incluye *usuario y contrasena automaticos* y permite elegir la *cantidad de dispositivos*.")
    lines.append("Para generar: `/generar <plan> <dispositivos>` o `/comprar <plan>`.")
    return "\n".join(lines)

# ---------- Manejo de mensajes ----------
def handle(chat_id, text):
    raw = (text or "").strip()
    low = raw.lower()

    if low in ("/start", "start", "menu", "hola"):
        msg = (
            "*8BALL - Bot de llaves*\n\n"
            "Genero llaves con *usuario y contrasena automaticos*.\n\n"
            "- /generar <plan> <dispositivos> - crear llave (ej: `/generar mensual 3`)\n"
            "- /comprar - comprar una llave\n"
            "- /precios - precios y planes\n"
            "- /mis_llaves - tus llaves y datos\n"
            "- /estado - ventas y stock\n"
            "- /soporte - contacto"
        )
        if is_admin(chat_id):
            msg += "\n- /free <plan> <dispositivos> - *admin*: llave gratis"
        send(chat_id, msg, reply_markup=menu(chat_id))
        return

    if low in ("/precios", "precios", "ver precios"):
        send(chat_id, texto_precios(), reply_markup=menu(chat_id))
        return

    if low in ("/llaves", "llaves", "planes"):
        lines = ["*Planes disponibles*\n"]
        for k, p in PLANES.items():
            lines.append("- *{}* - ${:.2f} / {} dias (stock: {}) `{}`".format(
                p["nombre"], p["precio"], p["dias"], DB["stock"].get(k, 0), k))
        lines.append("\nEjemplo: `/generar anual 5` genera una llave anual para 5 dispositivos.")
        send(chat_id, "\n".join(lines), reply_markup=menu(chat_id))
        return

    if low.startswith("/generar") or low.startswith("generar") or low.startswith("/comprar") or low.startswith("comprar"):
        partes = raw.split()
        prod = partes[1].lower() if len(partes) > 1 else None
        disp, _ = parse_dispositivos(" ".join(partes[2:]))
        if prod not in PLANES:
            opciones = "\n".join("- `{}` - {} ${:.2f}".format(k, v["nombre"], v["precio"]) for k, v in PLANES.items())
            send(chat_id, "Cual plan? Ejemplo: `/generar mensual 3`\n\n" + opciones, reply_markup=menu(chat_id))
            return
        r = crear_llave(chat_id, prod, disp, gratis=False)
        if not r["ok"]:
            send(chat_id, r["msg"], reply_markup=menu(chat_id))
            return
        send(chat_id, tarjeta(r["registro"], r["plan"]), reply_markup=menu(chat_id))
        if ADMIN_ID and int(chat_id) != int(ADMIN_ID):
            send(ADMIN_ID, "*Nueva llave generada*\nCliente: `{}`\nPlan: {}\nLlave: `{}`".format(
                chat_id, prod, r["registro"]["llave"]))
        return

    if low.startswith("/free") or "comprar gratis" in low:
        if not is_admin(chat_id):
            send(chat_id, "Este comando es solo para el admin.", reply_markup=menu(chat_id))
            return
        partes = raw.split()
        prod = partes[1].lower() if len(partes) > 1 else "mensual"
        disp, _ = parse_dispositivos(" ".join(partes[2:]))
        if prod not in PLANES:
            send(chat_id, "Uso: `/free mensual 3`, `/free trimestre 3` o `/free anual 5`.", reply_markup=menu(chat_id))
            return
        r = crear_llave(chat_id, prod, disp, gratis=True)
        if not r["ok"]:
            send(chat_id, r["msg"], reply_markup=menu(chat_id))
            return
        send(chat_id, "*Llave gratis (admin)*\n\n" + tarjeta(r["registro"], r["plan"]), reply_markup=menu(chat_id))
        return

    if low in ("/mis_llaves", "mis llaves", "mi_llave"):
        mias = [v for v in DB["llaves"] if str(v.get("cliente")) == str(chat_id)]
        if not mias:
            send(chat_id, "Aun no tienes llaves. Escribe `/generar mensual 3` para empezar.", reply_markup=menu(chat_id))
            return
        ult = mias[-1]
        send(chat_id, tarjeta(ult), reply_markup=menu(chat_id))
        if len(mias) > 1:
            send(chat_id, "Tienes *{}* llaves en total. La anterior mas reciente esta arriba.".format(len(mias)), reply_markup=menu(chat_id))
        return

    if low in ("/estado", "estado", "stats"):
        total = len(DB["llaves"])
        ingresos = sum(PLANES[v["plan"]]["precio"] for v in DB["llaves"] if not v.get("gratis"))
        lines = ["*Estado*\n", "Llaves generadas: *{}*".format(total),
                 "Ingresos: ${:.2f} USD".format(ingresos), "", "*Stock:*"]
        for k, p in PLANES.items():
            lines.append("- {}: {}".format(p["nombre"], DB["stock"].get(k, 0)))
        send(chat_id, "\n".join(lines), reply_markup=menu(chat_id))
        return

    if low in ("/soporte", "soporte", "ayuda"):
        send(chat_id, "*Soporte VANG*\n\nPara generar una llave: `/generar mensual 3`.\nPrecios: /precios.", reply_markup=menu(chat_id))
        return

    send(chat_id, "No entendi. Usa /start para ver el menu.", reply_markup=menu(chat_id))

# ---------- Loop principal ----------
def main():
    if not BOT_TOKEN:
        raise SystemExit("Falta TELEGRAM_BOT_TOKEN en el entorno.")
    print("VANG bot iniciado (long polling)...")
    print("Base de datos:", DATA_FILE)
    if ADMIN_ID:
        print("Admin ID configurado:", ADMIN_ID)
    offset = 0
    while True:
        try:
            r = call("getUpdates", offset=offset, timeout=30)
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                msg = u.get("message") or u.get("edited_message") or {}
                chat_id = msg.get("chat", {}).get("id")
                text = msg.get("text")
                if chat_id is not None and text is not None:
                    try:
                        handle(chat_id, text)
                    except Exception as e:
                        print("handle error:", e)
                        try:
                            send(chat_id, "Ocurrio un error. Intenta de nuevo con /start.")
                        except Exception:
                            pass
        except Exception as e:
            print("poll error:", e)
            time.sleep(3)

def selftest():
    """Simulacion local sin token: genera llaves para cada plan + una free."""
    print("=== VANG BOT SELFTEST ===")
    for plan in PLANES:
        r = crear_llave("selftest-client", plan, DISPOSITIVOS_DEFAULT)
        assert r["ok"], r
        reg = r["registro"]
        assert reg["llave"].startswith("VANG-"), reg["llave"]
        print("PLAN", plan, "->", reg["llave"], "| user:", reg["usuario"],
              "| pass:", reg["contrasena"], "| disp:", reg["dispositivos"],
              "| vence:", reg["vencimiento"])
    r = crear_llave("selftest-admin", "anual", 5, gratis=True)
    assert r["ok"], r
    print("FREE anual 5 ->", r["registro"]["llave"], "| user:", r["registro"]["usuario"])
    # custom credentials honored via parse + text check
    assert parse_dispositivos("5 dispositivos")[0] == 5
    assert parse_dispositivos("hola")[0] == DISPOSITIVOS_DEFAULT
    assert parse_dispositivos("0 dispositivos")[0] == DISPOSITIVOS_MIN
    assert parse_dispositivos("99 dispositivos")[0] == DISPOSITIVOS_MAX
    print("dispositivos parse: OK")
    print("=== SELFTEST PASSED ===")

if __name__ == "__main__":
    if "--selftest" in sys.argv or not BOT_TOKEN:
        selftest()
    else:
        main()