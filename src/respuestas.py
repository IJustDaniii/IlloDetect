"""Plantillas del bot. Sin IA: miran el directo actual y lo ultimo guardado."""
from datetime import date, datetime, timedelta

from . import fechas
from .config import ZONA


def _cita(texto, limpia=None):
    if not texto:
        return "💬 No detecté ninguna frase sobre el próximo directo."
    return f"💬 «{limpia or texto}»"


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


def _negado(datos, dia):
    return next((n for n in datos.get("sin_directo", []) if n["fecha"] == dia.isoformat()), None)


def _sobre_el_dia(datos, dia, nombre):
    """Si o no para ese dia, con el proximo directo si lo dijo. None si no se sabe."""
    objetivo = date.fromisoformat(datos["fecha_objetivo"]) if datos.get("fecha_objetivo") else None
    anuncia = datos.get("anuncia_directo") and objetivo
    if anuncia and objetivo == dia:
        return f"✅ Sí: dijo que {nombre} hay directo.{_detalle(datos)}\n\n{_cita(datos['cita_textual'], datos.get('cita_limpia'))}"

    negado = _negado(datos, dia)
    if anuncia and objetivo > dia:
        motivo = f"dijo que {nombre} no hay directo" if negado else f"{nombre} no, que él haya dicho"
        cuerpo = f"❌ No: {motivo}.\n📅 Próximo directo: {fechas.bonita(objetivo)}.{_detalle(datos)}"
        citas = [_cita(negado["cita_textual"], negado.get("cita_limpia"))] if negado else []
        anuncio = _cita(datos["cita_textual"], datos.get("cita_limpia"))
        if anuncio not in citas:
            citas.append(anuncio)
        return cuerpo + "\n\n" + "\n".join(citas)
    if negado:
        return f"❌ No: dijo que {nombre} no hay directo.\n\n{_cita(negado['cita_textual'], negado.get('cita_limpia'))}"
    return None


def resumen(datos, ahora=None):
    """Aviso de fin de directo y /ultimo: responde por hoy, o por manana si el anuncio es para manana."""
    hoy = (ahora or datetime.now(ZONA)).date()
    manana = hoy + timedelta(days=1)
    objetivo = datos.get("fecha_objetivo") if datos.get("anuncia_directo") else None
    cuerpo = None
    if objetivo == manana.isoformat() and not _negado(datos, hoy):
        cuerpo = _sobre_el_dia(datos, manana, "mañana")
    elif objetivo and date.fromisoformat(objetivo) < hoy:
        cuerpo = (f"📅 El último anuncio fue para el {fechas.bonita(objetivo)}, que ya pasó.\n\n"
                  f"{_cita(datos['cita_textual'], datos.get('cita_limpia'))}")
    else:
        cuerpo = _sobre_el_dia(datos, hoy, "hoy")
        if not cuerpo and _negado(datos, manana):
            cuerpo = _sobre_el_dia(datos, manana, "mañana")
    if not cuerpo:
        cabecera = ("❌ No: dijo que no habrá directo." if datos.get("anuncia_directo") is False
                    else "🤷 No dijo cuándo es el próximo directo.")
        cuerpo = f"{cabecera}\n\n{_cita_o_relacionadas(datos)}"
    return f"{cuerpo}\n{_origen(datos)}"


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
        return (vivo + "\n\n" if vivo else "") + resumen(datos, ahora)

    dia, nombre = dia_preguntado(texto, ahora.date())
    if vivo and nombre == "hoy":
        return f"{vivo}\n\nLo último que dijo al cerrar:\n{_cita_o_relacionadas(datos)}\n{_origen(datos)}"

    cuerpo = _sobre_el_dia(datos, dia, nombre)
    if not cuerpo and datos.get("anuncia_directo") and datos.get("fecha_objetivo"):
        cuerpo = (f"🤷 No sé nada de {nombre}. Lo último fue un anuncio para el "
                  f"{fechas.bonita(datos['fecha_objetivo'])}, que ya pasó.\n\n"
                  f"{_cita(datos['cita_textual'], datos.get('cita_limpia'))}")
    elif not cuerpo:
        cuerpo = f"🤷 No dijo nada claro sobre {nombre}.\n\n{_cita_o_relacionadas(datos)}"
    prefijo = f"{vivo}\n\n" if vivo else ("Ahora no está en directo.\n" if nombre == "hoy" else "")
    return f"{prefijo}{cuerpo}\n{_origen(datos)}"
