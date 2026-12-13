"""Usa el mismo motor del Worker para los avisos y el polling de Actions."""
import json
import subprocess
from datetime import datetime

from .config import RAIZ, ZONA


def lote(casos):
    salida = subprocess.run(
        ["node", str(RAIZ / "worker" / "cli.mjs")],
        input=json.dumps(casos), encoding="utf-8", capture_output=True, check=True, timeout=15,
    )
    return json.loads(salida.stdout)


def resumen(datos, ahora=None):
    return lote([{"resumen": True, "datos": datos, "ahora": (ahora or datetime.now(ZONA)).isoformat()}])[0]


def responder(texto, datos, directo, ahora=None, estado=None):
    return lote([{"texto": texto, "datos": datos, "directo": directo, "estado": estado or {},
                  "ahora": (ahora or datetime.now(ZONA)).isoformat()}])[0]
