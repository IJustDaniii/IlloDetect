"""Índice de voz privado. Cada intervalo se puede reintentar de manera independiente."""
import json
from datetime import datetime
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

from .config import env

TRAMO = 900


def llamar(datos):
    # No registrar URLs de Telegram, del Worker ni respuestas con texto del directo.
    for intento in range(3):
        try:
            url = requests.get("https://api.telegram.org/bot" + env("TELEGRAM_BOT_TOKEN") +
                               "/getWebhookInfo", timeout=12).json()["result"]["url"]
            host = urlsplit(url).hostname or ""
            if not re.fullmatch(r"illodetect-bot\.[a-z0-9-]+\.workers\.dev", host):
                raise ValueError()
            r = requests.post(f"https://{host}/archivo", json=datos, timeout=70,
                              allow_redirects=False, headers={"Authorization": "Bearer " + env("ARCHIVO_KEY")})
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, KeyError, ValueError):
            pass
        time.sleep(3 * (intento + 1))
    raise RuntimeError("No se pudo contactar con el índice privado")


def pendientes(duracion, en_vivo, partes):
    limite = max(0, (duracion - 120) // TRAMO * TRAMO) if en_vivo else duracion
    hechos = {p["inicio"]: p["fin"] for p in partes}
    return [[t, min(t + TRAMO, limite)] for t in range(0, limite, TRAMO)
            if hechos.get(t, 0) < min(t + TRAMO, limite)]


def preparar(vod, duracion, en_vivo):
    partes = llamar({"op": "estado", "vod": vod})["partes"]
    faltan = pendientes(duracion, en_vivo, partes)
    print(f"VOD {vod}: {len(partes)} tramos guardados, {len(faltan)} por analizar")
    return [{"vod": vod, "inicio": i, "fin": f} for i, f in faltan]


def audio(vod, inicio, fin, ruta):
    entorno = {k: v for k, v in os.environ.items() if k not in ("TELEGRAM_BOT_TOKEN", "ARCHIVO_KEY")}
    for n in range(3):
        try:
            flujo = subprocess.run(["yt-dlp", "--no-warnings", "-f", "Audio_Only/bestaudio/worst",
                                    "-g", "https://www.twitch.tv/videos/" + vod],
                                   env=entorno, capture_output=True, timeout=75, check=True, text=True).stdout.strip()
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-ss", str(inicio),
                            "-i", flujo, "-t", str(fin-inicio), "-vn", "-ac", "1", "-ar", "16000", str(ruta)],
                           env=entorno, capture_output=True, timeout=450, check=True)
            if ruta.stat().st_size >= max(0.5, (fin-inicio)*0.97) * 32000:
                return
        except subprocess.SubprocessError:
            pass
        time.sleep(10*(n+1))
    raise RuntimeError("Audio incompleto o no disponible")


def indexar(vod, inicio, fin):
    from .transcribir import _leer_wav
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    if not vod.isdigit() or not 0 <= inicio < fin <= inicio + TRAMO:
        raise ValueError("Intervalo inválido")
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "voz.wav"
        audio(vod, inicio, fin, ruta)
        modelo = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
        segmentos, _ = BatchedInferencePipeline(model=modelo).transcribe(
            _leer_wav(ruta), language="es", beam_size=2, batch_size=8, vad_filter=True,
            condition_on_previous_text=False)
        grupos = {}
        for seg in segmentos:
            if seg.no_speech_prob > .85 or seg.avg_logprob < -1.3:
                continue
            t = inicio + int(seg.start // 30)*30
            if t < fin:
                grupos.setdefault(t, []).append(seg.text.strip())
    lineas = [[t, " ".join(frases)] for t, frases in grupos.items()]
    r = llamar(dict(op="guardar", vod=vod, inicio=inicio, fin=fin, lineas=lineas))
    print(f"VOD {vod} {inicio}-{fin}: {len(lineas)} bloques de voz. Resumen: {r['resumen']}")


def informe(datos):
    duracion = int((datetime.fromisoformat(datos["fin_directo"]) - datetime.fromisoformat(datos["inicio_directo"])).total_seconds())
    partes = llamar({"op":"estado", "vod":datos["vod_id"]})["partes"]
    if pendientes(duracion, False, partes):
        return None
    print(f"Cobertura completa de {duracion}s, {sum(bool(p['resumen']) for p in partes)} resúmenes de {len(partes)}")
    texto = llamar({"op":"informe", "datos":datos, "estado":{}})["texto"]
    if len(texto) < 60 or datos["vod_url"] not in texto:
        raise RuntimeError("Informe incompleto")
    return texto


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        from .almacen import cargar
        from .config import DATOS
        d = cargar(DATOS)
        segundos = int((datetime.fromisoformat(d["fin_directo"]) - datetime.fromisoformat(d["inicio_directo"])).total_seconds())
        plan = preparar(d["vod_id"], segundos, False)
        if not plan:
            print(f"Informe generado en privado: {len(informe(d))} caracteres")
        with open(env("GITHUB_OUTPUT"), "a") as out:
            print("plan=" + json.dumps(plan), file=out)
    else:
        indexar(env("VOD"), int(env("INICIO")), int(env("FIN")))
