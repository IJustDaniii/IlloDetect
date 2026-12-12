"""Envio y lectura de mensajes. La URL lleva el token: nunca se imprime."""
import requests

from .config import env


class ErrorTelegram(RuntimeError):
    pass


def _api(metodo, **datos):
    token = env("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ErrorTelegram("Falta TELEGRAM_BOT_TOKEN")
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{metodo}", json=datos, timeout=30)
        cuerpo = r.json()
    except (requests.RequestException, ValueError) as e:
        raise ErrorTelegram(f"{metodo}: fallo de red ({type(e).__name__})") from None
    if not cuerpo.get("ok"):
        raise ErrorTelegram(f"{metodo}: {cuerpo.get('description', r.status_code)}")
    return cuerpo["result"]


def chat_id():
    return env("TELEGRAM_CHAT_ID")


def enviar(texto):
    """Envia a mi chat. No rompe el flujo si Telegram falla."""
    try:
        _api("sendMessage", chat_id=chat_id(), text=texto[:4000], disable_web_page_preview=True)
        return True
    except ErrorTelegram as e:
        print(f"::warning::Telegram: {e}")
        return False


def tiene_webhook():
    """Con webhook activo Telegram no permite getUpdates."""
    return bool(_api("getWebhookInfo").get("url"))


def actualizaciones(offset=None):
    datos = {"timeout": 0, "allowed_updates": ["message"]}
    if offset is not None:
        datos["offset"] = offset
    return _api("getUpdates", **datos)
