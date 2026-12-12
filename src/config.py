"""Configuracion. Las claves solo llegan por variables de entorno (GitHub Secrets)."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "state.json"
DATOS = RAIZ / "data" / "ultimo_directo.json"

ZONA = ZoneInfo("Europe/Madrid")


def env(nombre, defecto=""):
    return os.environ.get(nombre, "").strip() or defecto


CANAL = env("CANAL", "illojuan")
MINUTOS = float(env("MINUTOS", "3"))
MODELO_WHISPER = env("MODELO_WHISPER", "large-v3-turbo")
LLM_REPO = env("LLM_REPO", "Qwen/Qwen2.5-3B-Instruct-GGUF")
LLM_FICHERO = env("LLM_FICHERO", "qwen2.5-3b-instruct-q4_k_m.gguf")
