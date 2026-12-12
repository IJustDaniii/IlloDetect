"""Descarga solo el audio de los ultimos minutos de un VOD (yt-dlp + ffmpeg)."""
import subprocess
import time
import wave

MINIMO_SEGUNDOS = 30


def _ejecutar(orden):
    r = subprocess.run(orden, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        lineas = r.stderr.strip().splitlines()
        raise RuntimeError(f"{orden[0]}: {lineas[-1][:300] if lineas else r.returncode}")
    return r.stdout


def _duracion_wav(ruta):
    with wave.open(str(ruta)) as w:
        return w.getnframes() / w.getframerate()


def _con_ffmpeg(url, salida, minutos):
    """Pide a yt-dlp la URL del audio y la duracion; ffmpeg salta al offset."""
    salida_yt = _ejecutar(["yt-dlp", "--no-warnings", "-f", "Audio_Only/bestaudio/worst",
                           "--print", "%(duration)s", "--print", "urls", url]).split()
    duracion, flujo = float(salida_yt[0]), salida_yt[1]
    inicio = max(0, duracion - minutos * 60)
    _ejecutar(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(inicio), "-i", flujo,
               "-t", str(minutos * 60), "-vn", "-ac", "1", "-ar", "16000", str(salida)])


def _con_secciones(url, salida, minutos):
    """Plan B: que yt-dlp baje el tramo el solo."""
    bruto = salida.with_name("bruto")
    _ejecutar(["yt-dlp", "--no-warnings", "--force-overwrites", "-f", "Audio_Only/bestaudio/worst",
               "--download-sections", f"*-{int(minutos * 60)}-inf", "-o", f"{bruto}.%(ext)s", url])
    descargado = next(salida.parent.glob("bruto.*"))
    _ejecutar(["ffmpeg", "-y", "-loglevel", "error", "-i", str(descargado),
               "-vn", "-ac", "1", "-ar", "16000", str(salida)])


def descargar(url, salida, minutos=3, intentos=4, espera=60):
    salida.parent.mkdir(parents=True, exist_ok=True)
    error = None
    for n in range(1, intentos + 1):
        for metodo in (_con_ffmpeg, _con_secciones):
            try:
                metodo(url, salida, minutos)
                segundos = _duracion_wav(salida)
                if segundos < MINIMO_SEGUNDOS:
                    raise RuntimeError(f"audio demasiado corto ({segundos:.0f}s)")
                print(f"Audio: {segundos:.0f}s ({metodo.__name__})")
                return salida
            except Exception as e:
                error = e
                print(f"Intento {n}/{intentos} ({metodo.__name__}): {e}")
        if n < intentos:
            time.sleep(espera * n)
    raise RuntimeError(f"No se pudo descargar el audio (¿bloqueo de Twitch a yt-dlp?): {error}")
