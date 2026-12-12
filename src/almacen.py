"""Lectura y escritura de los JSON versionados en el repo."""
import json


def cargar(ruta, defecto=None):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {} if defecto is None else defecto


def guardar(ruta, datos):
    """Escribe solo si cambia. Devuelve True si ha escrito."""
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    if ruta.exists() and ruta.read_text(encoding="utf-8") == texto:
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return True
