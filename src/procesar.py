"""Flujo completo sobre un VOD: localizar, descargar, transcribir, extraer, guardar y avisar.

Variables: VOD_URL (opcional, para pruebas), STREAM_ID (opcional), ESPERA (segundos),
AVISAR (1/0).
"""
import re
import sys
import time
from datetime import datetime, timezone

from . import almacen, audio, respuestas, telegram
from .config import CANAL, DATOS, MINUTOS, RAIZ, ZONA, env
from .extraer import extraer
from .transcribir import transcribir
from .twitch import Twitch, inicio_fin


def id_de_url(url):
    m = re.search(r"(?:videos/|^v?)(\d{6,})", url.strip())
    if not m:
        raise ValueError("La URL no parece un VOD de Twitch (https://www.twitch.tv/videos/123456789)")
    return m.group(1)


def buscar_vod(twitch, stream_id, intentos=8, espera=120):
    """El VOD puede tardar en aparecer o en terminar de crecer: reintenta."""
    anterior = None
    for n in range(1, intentos + 1):
        lista = twitch.vods(CANAL)
        video = next((v for v in lista if v.get("stream_id") == stream_id), None) if stream_id else (lista[0] if lista else None)
        if video:
            if anterior == video["duration"]:
                return video
            anterior = video["duration"]
            time.sleep(45)
            continue
        print(f"VOD todavia no disponible ({n}/{intentos})")
        if n < intentos:
            time.sleep(espera)
    if anterior:
        return video
    raise RuntimeError("El VOD no aparece en Twitch (¿VOD desactivado o borrado?)")


def guardar_si_es_reciente(datos):
    """Una prueba con un VOD antiguo no pisa lo guardado de uno mas nuevo."""
    previo = almacen.cargar(DATOS)
    if previo.get("inicio_directo", "") > datos["inicio_directo"]:
        print("Ya hay guardado un directo mas reciente: no lo sobrescribo.")
        return False
    return almacen.guardar(DATOS, datos)


def procesar():
    twitch = Twitch()
    url = env("VOD_URL")
    if url:
        video = twitch.vod(id_de_url(url))
        if not video:
            raise RuntimeError("Ese VOD no existe o no esta disponible")
    else:
        time.sleep(int(env("ESPERA", "90")))
        if twitch.directo(CANAL):
            print("Sigue (o ha vuelto a estar) en directo: se procesara cuando termine.")
            return
        video = buscar_vod(twitch, env("STREAM_ID"))

    inicio, fin = inicio_fin(video)
    print(f"VOD {video['id']} ({video['duration']}): {video['title']}")
    wav = audio.descargar(video["url"], RAIZ / "work" / "final.wav", MINUTOS)
    texto = transcribir(wav)
    wav.unlink(missing_ok=True)
    print(f"Transcripcion: {len(texto.split())} palabras")

    resultado = extraer(texto, fin.astimezone(ZONA))
    datos = {
        "vod_id": video["id"],
        "stream_id": video.get("stream_id"),
        "vod_url": video["url"],
        "titulo": video["title"],
        "inicio_directo": inicio.isoformat(),
        "fin_directo": fin.isoformat(),
        **resultado,
        "procesado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    print(almacen.json.dumps(datos, ensure_ascii=False, indent=2))
    if env("AVISAR", "1") == "1" and (url or not twitch.directo(CANAL)):
        completo = None
        if not url and env("ARCHIVO_KEY"):
            try:
                from .archivo import informe
                completo = informe(datos)
            except Exception:
                print("El informe completo se reintentará desde vigilancia.")
        if completo:
            datos["informe_enviado"] = telegram.enviar("📺 Directo terminado.\n\n" + completo)
        else:
            telegram.enviar("📺 Directo terminado.\n\n" + respuestas.resumen(datos))
    guardar_si_es_reciente(datos)


def main():
    try:
        procesar()
    except Exception as e:
        if env("AVISAR", "1") == "1":
            telegram.enviar(f"⚠️ IlloDetect: fallo al procesar el VOD.\n{type(e).__name__}: {str(e)[:500]}")
        print(f"::error::{type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
