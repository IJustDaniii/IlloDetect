"""Se ejecuta cada 5 minutos: detecta el fin del directo y atiende el bot."""
import os
import time
from datetime import datetime

from . import almacen, respuestas, telegram
from .config import CANAL, DATOS, ESTADO, ZONA
from .twitch import Twitch

MAX_INTENTOS = 3
REINTENTO_SEGUNDOS = 40 * 60


def decidir(estado, directo, vods, datos, ahora):
    """Logica pura. Devuelve (estado_nuevo, stream_id_a_procesar | None, aviso | None)."""
    nuevo = {"en_directo": False, "stream_id": None, "vod_procesado": None, "pendiente": None, **estado}
    pendiente = nuevo["pendiente"]
    ultimo = vods[0] if vods else None

    # Un inicio por día para no contar reconexiones como aperturas distintas.
    inicios = {}
    for vod in reversed(vods):
        if vod.get("created_at"):
            inicio = datetime.fromisoformat(vod["created_at"]).astimezone(ZONA)
            inicios.setdefault(inicio.date().isoformat(), inicio.strftime("%H:%M"))
    if inicios:
        nuevo["inicios"] = inicios

    if directo:
        nuevo.update(en_directo=True, stream_id=directo["id"])
        return nuevo, None, None

    if nuevo["en_directo"]:  # de directo a offline
        pendiente = {"stream_id": nuevo["stream_id"], "intentos": 0, "lanzado": 0}
    elif not pendiente and ultimo and ultimo["id"] not in (nuevo["vod_procesado"], datos.get("vod_id")):
        # Red de seguridad: un directo que empezo y acabo entre dos comprobaciones.
        pendiente = {"stream_id": ultimo.get("stream_id"), "intentos": 0, "lanzado": 0}
    nuevo.update(en_directo=False, stream_id=None)

    lanzar, aviso = None, None
    if pendiente:
        if pendiente["stream_id"] and datos.get("stream_id") == pendiente["stream_id"]:
            nuevo["vod_procesado"], pendiente = datos.get("vod_id"), None
        elif ahora - pendiente["lanzado"] >= REINTENTO_SEGUNDOS:
            if pendiente["intentos"] >= MAX_INTENTOS:
                aviso = ("⚠️ IlloDetect: no he podido procesar el último directo tras "
                         f"{MAX_INTENTOS} intentos. Mira la pestaña Actions del repo.")
                nuevo["vod_procesado"], pendiente = (ultimo or {}).get("id"), None
            else:
                pendiente = {**pendiente, "intentos": pendiente["intentos"] + 1, "lanzado": int(ahora)}
                lanzar = pendiente["stream_id"] or ""
    nuevo["pendiente"] = pendiente
    return nuevo, lanzar, aviso


def atender_bot(directo):
    mio = telegram.chat_id()
    if not mio:
        print("Sin TELEGRAM_CHAT_ID: no atiendo el bot.")
        return
    if telegram.tiene_webhook():
        print("Bot: hay un webhook (Worker de Cloudflare), contesta el.")
        return
    novedades = telegram.actualizaciones()
    datos = almacen.cargar(DATOS)
    contestados = 0
    for u in novedades:
        mensaje = u.get("message") or {}
        # Solo mi chat. Los demas se descartan sin contestar ni registrar nada.
        if str(mensaje.get("chat", {}).get("id")) != mio or not mensaje.get("text"):
            continue
        if time.time() - mensaje.get("date", 0) > 24 * 3600:
            continue
        telegram.enviar(respuestas.responder(mensaje["text"], datos, directo, estado=almacen.cargar(ESTADO)))
        contestados += 1
    if novedades:  # confirma lo leido para que no se repita
        telegram.actualizaciones(offset=novedades[-1]["update_id"] + 1)
    print(f"Bot: {contestados} mensaje(s) contestado(s).")


def salida(nombre, valor):
    ruta = os.environ.get("GITHUB_OUTPUT")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"{nombre}={valor}\n")


def main():
    twitch = Twitch()
    directo = twitch.directo(CANAL)
    print(f"{CANAL}: {'EN DIRECTO' if directo else 'offline'}")
    estado, lanzar, aviso = decidir(
        almacen.cargar(ESTADO), directo, [] if directo else twitch.vods(CANAL, n=20),
        almacen.cargar(DATOS), time.time(),
    )
    almacen.guardar(ESTADO, estado)
    salida("procesar", "true" if lanzar is not None else "false")
    salida("stream_id", lanzar or "")
    if aviso:
        telegram.enviar(aviso)
    try:
        atender_bot(directo)
    except telegram.ErrorTelegram as e:
        print(f"::warning::Telegram: {e}")


if __name__ == "__main__":
    main()
