# VANG 8 Ball Pool Mod + Telegram Key Bot

Mod de 8 Ball Pool con menú propio (VANG) y bot de Telegram para generar y vender llaves.

## Qué incluye
- **VANG_8Ball_Pool_final.ipa** — el .ipa con el menú original reemplazado por el panel VANG:
  - Se quitó la API de llaves original (la que se vende por separado).
  - Las llaves ahora empiezan con **VANG-XXXX-XXXX-XXXX**.
  - Al abrir el panel puedes crear tu usuario y contraseña (o usar la llave generada por el bot) y elegir la cantidad de dispositivos.
- **telegram-bot.py** — bot de Telegram (solo librería estándar) para generar llaves:
  - `/generar` genera llave + usuario + contraseña automáticos; solo eliges plan y dispositivos.
  - `/llaves`, `/precios`, `/comprar`, `/mis_llaves`, `/estado`, `/soporte`, `/free` (admin).
  - Persiste todo en `keys.json`.

## Uso del bot
```bash
TELEGRAM_BOT_TOKEN=<token> python3 telegram-bot.py
```
(El token lo das en Settings → Messaging o desde @BotFather; el bot guarda las llaves en keys.json.)

## Instalación del .ipa en iPhone (sin jailbreak)
1. Descarga `VANG_8Ball_Pool_final.ipa`.
2. Instálalo con ESign / SideStore / AltStore (firman con tu certificado o re-firman con ldid).
3. Abre el mod, escribe tu usuario/contraseña o pega la llave VANG y entra.
