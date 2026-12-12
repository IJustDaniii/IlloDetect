"""Plantillas del bot. Sin IA: miran el directo actual y lo ultimo guardado."""
from datetime import date, datetime, timedelta

from . import fechas
from .config import ZONA


def _cita(texto, limpia=None):
    if not texto:
        return "💬 No detecté ninguna frase sobre el próximo directo."
    return f"💬 «{limpia}»\n📝 Literal: «{texto}»" if limpia else f"💬 «{texto}»"


def _origen(datos):
    fin = datetime.fromisoformat(datos["fin_directo"]).astimezone(ZONA)
    return f"(directo del {fechas.bonita(fechas.referencia(fin))}: {datos['vod_url']})"


def _detalle(datos):
    extra = ""
    if datos.get("hora"):
        extra += f"\n🕒 Hora: {datos['hora']}"
    if datos.get("tema"):
        extra += f"\n🎮 Tema: {datos['tema']}"
    if datos.get("confianza", 0) < 0.6:
        extra += "\n🤔 No estoy muy seguro, fíate de la cita."
    return extra


def _cita_o_relacionadas(datos):
    if datos.get("cita_textual"):
        return _cita(datos["cita_textual"], datos.get("cita_limpia"))
    relacionadas = datos.get("frases_relacionadas") or []
    if relacionadas:
        return "No anunció fecha. Lo más parecido que dijo:\n💬 «" + " […] ".join(relacionadas[-3:]) + "»"
    return _cita(None)


def resumen(datos):
    if datos.get("anuncia_directo"):
        fecha = datos.get("fecha_objetivo")
        cuando = fechas.bonita(fecha) if fecha else datos.get("cuando")
        cabecera = f"Próximo directo: {cuando}."
    elif datos.get("anuncia_directo") is False:
        cabecera = "Dijo que no habrá directo."
    else:
        cabecera = "No dijo cuándo es el próximo directo."
    return f"{cabecera}{_detalle(datos)}\n\n{_cita_o_relacionadas(datos)}\n{_origen(datos)}"


def dia_preguntado(texto, hoy):
    t = fechas.normalizar(texto)
    if "pasado manana" in t:
        return hoy + timedelta(days=2), "pasado mañana"
    if "manana" in fechas.FRANJA.sub(" ", t).split():
        return hoy + timedelta(days=1), "mañana"
    for i, nombre in enumerate(fechas.DIAS):
        if nombre in t.split():
            return hoy + timedelta(days=(i - hoy.weekday()) % 7), f"el {fechas.DIAS_BONITOS[i]}"
    return hoy, "hoy"


def responder(texto, datos, directo, ahora=None):
    """directo: datos de Helix si esta en vivo, None si no. datos: ultimo_directo.json."""
    ahora = ahora or datetime.now(ZONA)
    t = fechas.normalizar(texto)
    if t.startswith(("ayuda", "help")) or texto.strip() in ("/start", "/ayuda", "/help"):
        return ("Pregúntame «¿hoy hay directo?», «¿y mañana?», «¿el lunes hay directo?» o "
                "«¿qué dijo?» (/ultimo).")

    vivo = ""
    if directo:
        vivo = (f"🔴 ¡Está en directo ahora!\n{directo.get('title', '')} ({directo.get('game_name', '')})\n"
                f"https://www.twitch.tv/{directo.get('user_login', 'illojuan')}")
    if not datos:
        return vivo or "Ahora no está en directo y todavía no he analizado ningún VOD."

    if texto.strip().startswith("/ultimo") or "que dijo" in t or "ultimo" in t:
        return (vivo + "\n\n" if vivo else "") + resumen(datos)

    dia, nombre = dia_preguntado(texto, ahora.date())
    iso = dia.isoformat()
    if vivo and nombre == "hoy":
        return f"{vivo}\n\nLo último que dijo al cerrar:\n{_cita_o_relacionadas(datos)}\n{_origen(datos)}"

    negado = next((n for n in datos.get("sin_directo", []) if n["fecha"] == iso), None)
    objetivo = datos.get("fecha_objetivo")
    if datos.get("anuncia_directo") and objetivo == iso:
        cuerpo = f"✅ Sí: dijo que {nombre} hay directo.{_detalle(datos)}\n\n{_cita(datos['cita_textual'], datos.get('cita_limpia'))}"
    elif negado:
        cuerpo = f"❌ No: dijo que {nombre} no hay directo.\n\n{_cita(negado['cita_textual'], negado.get('cita_limpia'))}"
    elif datos.get("anuncia_directo") and objetivo and date.fromisoformat(objetivo) > dia:
        cuerpo = (f"Sobre {nombre} no dijo nada claro; anunció el próximo para el {fechas.bonita(objetivo)}."
                  f"{_detalle(datos)}\n\n{_cita(datos['cita_textual'], datos.get('cita_limpia'))}")
    elif datos.get("anuncia_directo") and objetivo:
        cuerpo = (f"🤷 No sé nada de {nombre}. Lo último fue un anuncio para el {fechas.bonita(objetivo)}, "
                  f"que ya pasó.\n\n{_cita(datos['cita_textual'], datos.get('cita_limpia'))}")
    else:
        cuerpo = f"🤷 No dijo nada claro sobre {nombre}.\n\n{_cita_o_relacionadas(datos)}"
    prefijo = f"{vivo}\n\n" if vivo else ("Ahora no está en directo.\n" if nombre == "hoy" else "")
    return f"{prefijo}{cuerpo}\n{_origen(datos)}"
