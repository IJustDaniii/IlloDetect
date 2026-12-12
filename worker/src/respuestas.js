// Mismas plantillas que src/respuestas.py. tests/test_worker.py comprueba que coinciden.
const DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"];
const DIAS_BONITOS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
  "septiembre", "octubre", "noviembre", "diciembre"];
const FRANJA = /\b(por|de|en|esta|toda|cada|a) (la )?manana\b/g;

export function normalizar(texto) {
  return texto.toLowerCase().normalize("NFD").replace(/\p{Mn}/gu, "")
    .replace(/[^a-z0-9: ]/g, " ").replace(/\s+/g, " ").trim();
}

// Las fechas son cadenas AAAA-MM-DD; se operan en UTC para que no influya la zona horaria.
const utc = (iso) => new Date(`${iso}T00:00:00Z`);
const diaSemana = (iso) => (utc(iso).getUTCDay() + 6) % 7; // lunes = 0
const sumar = (iso, dias) => new Date(utc(iso).getTime() + dias * 86400000).toISOString().slice(0, 10);

export function bonita(iso) {
  const f = utc(iso);
  return `${DIAS_BONITOS[diaSemana(iso)]} ${f.getUTCDate()} de ${MESES[f.getUTCMonth()]}`;
}

export function enMadrid(momento) {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", hourCycle: "h23",
  }).formatToParts(momento).map((x) => [x.type, x.value]));
  return { iso: `${p.year}-${p.month}-${p.day}`, hora: Number(p.hour) };
}

function cita(texto, limpia) {
  if (!texto) return "💬 No detecté ninguna frase sobre el próximo directo.";
  return limpia ? `💬 «${limpia}»\n📝 Literal: «${texto}»` : `💬 «${texto}»`;
}

function origen(datos) {
  const fin = enMadrid(new Date(datos.fin_directo));
  const dia = fin.hora < 6 ? sumar(fin.iso, -1) : fin.iso;
  return `(directo del ${bonita(dia)}: ${datos.vod_url})`;
}

function detalle(datos) {
  let extra = "";
  if (datos.hora) extra += `\n🕒 Hora: ${datos.hora}`;
  if (datos.tema) extra += `\n🎮 Tema: ${datos.tema}`;
  if ((datos.confianza ?? 0) < 0.6) extra += "\n🤔 No estoy muy seguro, fíate de la cita.";
  return extra;
}

function citaORelacionadas(datos) {
  if (datos.cita_textual) return cita(datos.cita_textual, datos.cita_limpia);
  const relacionadas = datos.frases_relacionadas ?? [];
  if (relacionadas.length) {
    return "No anunció fecha. Lo más parecido que dijo:\n💬 «" + relacionadas.slice(-3).join(" […] ") + "»";
  }
  return cita(null);
}

export function resumen(datos) {
  let cabecera = "No dijo cuándo es el próximo directo.";
  if (datos.anuncia_directo) {
    cabecera = `Próximo directo: ${datos.fecha_objetivo ? bonita(datos.fecha_objetivo) : datos.cuando}.`;
  } else if (datos.anuncia_directo === false) {
    cabecera = "Dijo que no habrá directo.";
  }
  return `${cabecera}${detalle(datos)}\n\n${citaORelacionadas(datos)}\n${origen(datos)}`;
}

export function diaPreguntado(texto, hoy) {
  const t = normalizar(texto);
  if (t.includes("pasado manana")) return [sumar(hoy, 2), "pasado mañana"];
  if (t.replace(FRANJA, " ").split(" ").includes("manana")) return [sumar(hoy, 1), "mañana"];
  const palabras = t.split(" ");
  for (let i = 0; i < DIAS.length; i++) {
    if (palabras.includes(DIAS[i])) {
      return [sumar(hoy, (i - diaSemana(hoy) + 7) % 7), `el ${DIAS_BONITOS[i]}`];
    }
  }
  return [hoy, "hoy"];
}

// directo: datos de Helix si esta en vivo, null si no. datos: ultimo_directo.json.
export function responder(texto, datos, directo, ahora = new Date()) {
  const t = normalizar(texto);
  if (t.startsWith("ayuda") || t.startsWith("help") || ["/start", "/ayuda", "/help"].includes(texto.trim())) {
    return "Pregúntame «¿hoy hay directo?», «¿y mañana?», «¿el lunes hay directo?» o «¿qué dijo?» (/ultimo).";
  }
  let vivo = "";
  if (directo) {
    vivo = `🔴 ¡Está en directo ahora!\n${directo.title ?? ""} (${directo.game_name ?? ""})\n` +
      `https://www.twitch.tv/${directo.user_login ?? "illojuan"}`;
  }
  if (!datos) return vivo || "Ahora no está en directo y todavía no he analizado ningún VOD.";

  if (texto.trim().startsWith("/ultimo") || t.includes("que dijo") || t.includes("ultimo")) {
    return (vivo ? `${vivo}\n\n` : "") + resumen(datos);
  }

  const [dia, nombre] = diaPreguntado(texto, enMadrid(ahora).iso);
  if (vivo && nombre === "hoy") {
    return `${vivo}\n\nLo último que dijo al cerrar:\n${citaORelacionadas(datos)}\n${origen(datos)}`;
  }

  const negado = (datos.sin_directo ?? []).find((n) => n.fecha === dia);
  const objetivo = datos.fecha_objetivo;
  let cuerpo;
  if (datos.anuncia_directo && objetivo === dia) {
    cuerpo = `✅ Sí: dijo que ${nombre} hay directo.${detalle(datos)}\n\n${cita(datos.cita_textual, datos.cita_limpia)}`;
  } else if (negado) {
    cuerpo = `❌ No: dijo que ${nombre} no hay directo.\n\n${cita(negado.cita_textual, negado.cita_limpia)}`;
  } else if (datos.anuncia_directo && objetivo && objetivo > dia) {
    cuerpo = `Sobre ${nombre} no dijo nada claro; anunció el próximo para el ${bonita(objetivo)}.` +
      `${detalle(datos)}\n\n${cita(datos.cita_textual, datos.cita_limpia)}`;
  } else if (datos.anuncia_directo && objetivo) {
    cuerpo = `🤷 No sé nada de ${nombre}. Lo último fue un anuncio para el ${bonita(objetivo)}, ` +
      `que ya pasó.\n\n${cita(datos.cita_textual, datos.cita_limpia)}`;
  } else {
    cuerpo = `🤷 No dijo nada claro sobre ${nombre}.\n\n${citaORelacionadas(datos)}`;
  }
  const prefijo = vivo ? `${vivo}\n\n` : nombre === "hoy" ? "Ahora no está en directo.\n" : "";
  return `${prefijo}${cuerpo}\n${origen(datos)}`;
}
