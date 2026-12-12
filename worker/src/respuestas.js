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
  return `💬 «${limpia || texto}»`;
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

const negadoEl = (datos, dia) => (datos.sin_directo ?? []).find((n) => n.fecha === dia);

// Si o no para ese dia, con el proximo directo si lo dijo. null si no se sabe.
function sobreElDia(datos, dia, nombre) {
  const objetivo = datos.fecha_objetivo;
  const anuncia = datos.anuncia_directo && objetivo;
  if (anuncia && objetivo === dia) {
    return `✅ Sí: dijo que ${nombre} hay directo.${detalle(datos)}\n\n${cita(datos.cita_textual, datos.cita_limpia)}`;
  }
  const negado = negadoEl(datos, dia);
  if (anuncia && objetivo > dia) {
    const motivo = negado ? `dijo que ${nombre} no hay directo` : `${nombre} no, que él haya dicho`;
    const citas = negado ? [cita(negado.cita_textual, negado.cita_limpia)] : [];
    const anuncio = cita(datos.cita_textual, datos.cita_limpia);
    if (!citas.includes(anuncio)) citas.push(anuncio);
    return `❌ No: ${motivo}.\n📅 Próximo directo: ${bonita(objetivo)}.${detalle(datos)}\n\n${citas.join("\n")}`;
  }
  if (negado) {
    return `❌ No: dijo que ${nombre} no hay directo.\n\n${cita(negado.cita_textual, negado.cita_limpia)}`;
  }
  return null;
}

// Aviso de fin de directo y /ultimo: responde por hoy, o por manana si el anuncio es para manana.
export function resumen(datos, ahora = new Date()) {
  const hoy = enMadrid(ahora).iso;
  const manana = sumar(hoy, 1);
  const objetivo = datos.anuncia_directo ? datos.fecha_objetivo : null;
  let cuerpo;
  if (objetivo === manana && !negadoEl(datos, hoy)) {
    cuerpo = sobreElDia(datos, manana, "mañana");
  } else if (objetivo && objetivo < hoy) {
    cuerpo = `📅 El último anuncio fue para el ${bonita(objetivo)}, que ya pasó.\n\n` +
      cita(datos.cita_textual, datos.cita_limpia);
  } else {
    cuerpo = sobreElDia(datos, hoy, "hoy");
    if (!cuerpo && negadoEl(datos, manana)) cuerpo = sobreElDia(datos, manana, "mañana");
  }
  if (!cuerpo) {
    const cabecera = datos.anuncia_directo === false
      ? "❌ No: dijo que no habrá directo." : "🤷 No dijo cuándo es el próximo directo.";
    cuerpo = `${cabecera}\n\n${citaORelacionadas(datos)}`;
  }
  return `${cuerpo}\n${origen(datos)}`;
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
    return (vivo ? `${vivo}\n\n` : "") + resumen(datos, ahora);
  }

  const [dia, nombre] = diaPreguntado(texto, enMadrid(ahora).iso);
  if (vivo && nombre === "hoy") {
    return `${vivo}\n\nLo último que dijo al cerrar:\n${citaORelacionadas(datos)}\n${origen(datos)}`;
  }

  let cuerpo = sobreElDia(datos, dia, nombre);
  if (!cuerpo && datos.anuncia_directo && datos.fecha_objetivo) {
    cuerpo = `🤷 No sé nada de ${nombre}. Lo último fue un anuncio para el ${bonita(datos.fecha_objetivo)}, ` +
      `que ya pasó.\n\n${cita(datos.cita_textual, datos.cita_limpia)}`;
  } else if (!cuerpo) {
    cuerpo = `🤷 No dijo nada claro sobre ${nombre}.\n\n${citaORelacionadas(datos)}`;
  }
  const prefijo = vivo ? `${vivo}\n\n` : nombre === "hoy" ? "Ahora no está en directo.\n" : "";
  return `${prefijo}${cuerpo}\n${origen(datos)}`;
}
