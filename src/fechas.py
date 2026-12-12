"""Convierte 'manana', 'el lunes', 'a las 6'... en fechas, con la fecha del directo."""
import re
import unicodedata
from datetime import date, timedelta

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
DIAS_BONITOS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

# 'por la manana', 'esta manana'... hablan de la franja del dia, no del dia siguiente.
FRANJA = re.compile(r"\b(por|de|en|esta|toda|cada|a) (la )?manana\b")


def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9: ]", " ", sin_tildes)).strip()


def referencia(momento_local):
    """Dia 'de hoy' para quien habla: de madrugada sigue siendo el dia anterior."""
    dia = momento_local.date()
    return dia - timedelta(days=1) if momento_local.hour < 6 else dia


def menciones(texto, momento_local):
    """Lista de (fecha, expresion) que se mencionan en una frase."""
    t = FRANJA.sub(" ", normalizar(texto))
    t = re.sub(rf"\b(noche|nochecita|tarde|tardecita) de ({'|'.join(DIAS)})\b", " ", t)
    base = referencia(momento_local)
    res = []
    if "pasado manana" in t:
        res.append((base + timedelta(days=2), "pasado mañana"))
        t = t.replace("pasado manana", " ")
    if re.search(r"\bmanana\b", t):
        res.append((base + timedelta(days=1), "mañana"))
    for i, nombre in enumerate(DIAS):
        if re.search(rf"\b{nombre}\b", t):
            # 'los lunes' es una costumbre, no un anuncio concreto.
            if re.search(rf"\blos {nombre}\b", t):
                continue
            salto = (i - base.weekday()) % 7 or 7
            res.append((base + timedelta(days=salto), f"el {DIAS_BONITOS[i]}"))
    m = re.search(r"\bel (?:dia )?([0-3]?\d)(?: de (" + "|".join(MESES) + r"))?\b", t)
    if m and (m.group(2) or "el dia" in m.group(0)):
        fecha = _dia_del_mes(int(m.group(1)), m.group(2), base)
        if fecha:
            res.append((fecha, m.group(0)))
    if re.search(r"\b(finde|fin de semana)\b", t) and not res:
        res.append((base + timedelta(days=(5 - base.weekday()) % 7 or 7), "el fin de semana"))
    if not res and re.search(r"\b(hoy|esta tarde|esta noche|luego|en un rato|mas tarde)\b", t):
        res.append((momento_local.date(), "hoy"))
    return res


def _dia_del_mes(dia, mes, base):
    anio, numero = base.year, (MESES.index(mes) + 1 if mes else base.month)
    for _ in range(2):
        try:
            fecha = date(anio, numero, dia)
        except ValueError:
            return None
        if fecha >= base:
            return fecha
        if mes:
            anio += 1
        else:
            numero, anio = (1, anio + 1) if numero == 12 else (numero + 1, anio)
    return None


HORA = re.compile(
    r"\ba (?:las|la) (\d{1,2}(?::\d{2})?|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)"
    r"( y media| y cuarto)?( de la (?:manana|tarde|noche))?"
)


def hora(texto):
    """La hora tal como la dijo ('a las 6 y media'), o None."""
    m = HORA.search(normalizar(texto))
    return m.group(0).replace("manana", "mañana") if m else None


def bonita(fecha):
    if isinstance(fecha, str):
        fecha = date.fromisoformat(fecha)
    return f"{DIAS_BONITOS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"
