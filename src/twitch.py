"""Cliente minimo de la API Helix de Twitch (client credentials)."""
import re
from datetime import datetime, timedelta

import requests

from .config import env


class Twitch:
    def __init__(self):
        cliente = env("TWITCH_CLIENT_ID")
        secreto = env("TWITCH_CLIENT_SECRET")
        if not cliente or not secreto:
            raise RuntimeError("Faltan TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET")
        r = requests.post(
            "https://id.twitch.tv/oauth2/token",
            data={"client_id": cliente, "client_secret": secreto, "grant_type": "client_credentials"},
            timeout=20,
        )
        if r.status_code != 200:
            raise RuntimeError(f"Twitch rechaza las credenciales (HTTP {r.status_code})")
        self.sesion = requests.Session()
        self.sesion.headers.update(
            {"Client-Id": cliente, "Authorization": f"Bearer {r.json()['access_token']}"}
        )

    def _get(self, ruta, **params):
        r = self.sesion.get(f"https://api.twitch.tv/helix/{ruta}", params=params, timeout=20)
        r.raise_for_status()
        return r.json()["data"]

    def directo(self, canal):
        """Datos del directo en curso, o None."""
        datos = self._get("streams", user_login=canal)
        return datos[0] if datos else None

    def vods(self, canal, n=5):
        usuario = self._get("users", login=canal)
        if not usuario:
            raise RuntimeError(f"No existe el canal {canal}")
        return self._get("videos", user_id=usuario[0]["id"], type="archive", first=n)

    def vod(self, vod_id):
        datos = self._get("videos", id=vod_id)
        return datos[0] if datos else None


def segundos(duracion):
    """'4h54m10s' -> 17650"""
    total = 0
    for valor, unidad in re.findall(r"(\d+)([hms])", duracion or ""):
        total += int(valor) * {"h": 3600, "m": 60, "s": 1}[unidad]
    return total


def inicio_fin(video):
    inicio = datetime.fromisoformat(video["created_at"].replace("Z", "+00:00"))
    return inicio, inicio + timedelta(seconds=segundos(video["duration"]))
