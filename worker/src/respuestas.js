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
    minute: "2-digit", hour: "2-digit", hourCycle: "h23",
  }).formatToParts(momento).map((x) => [x.type, x.value]));
  return { iso: `${p.year}-${p.month}-${p.day}`, hora: Number(p.hour), minuto: Number(p.minute) };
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

// Clasificador local por vecinos próximos con trigramas. Tolera erratas
// sin enviar las preguntas a un servicio externo.
const ejemplos = {
  resumen: ["que dijo", "que comento", "que dijo al despedirse", "resumen", "ultimo directo", "cuando vuelve", "proximo stream", "cuando es el siguiente"],
  hora: ["a que hora abre", "a que hora empieza", "cuando arranca", "hora", "horario", "a que hora enciende"],
  juego: ["a que juega", "que va a jugar", "que jugara", "que juego", "que va a hacer", "de que va", "tema", "que toca"],
  motivo: ["por que no abre", "por que no hay directo", "por que no", "que ha pasado", "motivo"],
  estado: ["hay directo", "abre", "esta en directo", "va a encender", "hace stream", "esta online"],
};
function vector(t) {
  const frase = "  " + t + "  ";
  return new Set(Array.from({length: frase.length - 2}, (_, i) => frase.slice(i, i + 3)));
}
const muestras = Object.entries(ejemplos).flatMap(([tipo, frases]) => frases.map(f => [tipo, vector(f)]));
export function intencion(t) {
  const v = vector(t.replace(/\b(illojuan|juan|hoy|manana|pasado|el|lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b/g, "").replace(/\s+/g," ").trim());
  let mejor = 0.41, clase = "estado";
  for (const [tipo, ejemplo] of muestras) {
    let n = 0;
    for (const x of ejemplo) if (v.has(x)) n++;
    const sim = n / Math.sqrt(v.size * ejemplo.size);
    if (sim > mejor) { mejor = sim; clase = tipo; }
  }
  return clase;
}

function limite(hora) {
  const base = 21 * 60 + 30;
  const m = normalizar(hora || "").match(/a las? (\d{1,2}|nueve|diez|once|doce)(?::(\d\d)| y (media|cuarto))?( de la noche)?/);
  if (!m) return base;
  let h = Number(m[1]) || ({nueve:9, diez:10, once:11, doce:12})[m[1]];
  if (h < 12 && (m[4] || h >= 9) && !normalizar(hora).includes("manana")) h += 12;
  const min = Number(m[2] || 0) || (m[3] === "media" ? 30 : m[3] ? 15 : 0);
  return h < 24 && min < 60 && h*60 + min >= base ? h*60 + min + 30 : base;
}
function detalles(d, tipo) {
  const partes = [];
  if (d.hora) partes.push("🕒 " + d.hora.replace(/^a /, "A ") + " (hora peninsular).");
  else if (tipo === "hora") partes.push("No concretó la hora.");
  if (d.tema) partes.push("🎮 " + d.tema);
  else if (tipo === "juego") partes.push("No concretó el juego.");
  if (d.actividad && d.actividad !== d.tema) partes.push("💡 Una posibilidad que mencionó era " + d.actividad + ".");
  return partes;
}
function plan(d, dia, nombre, tipo) {
  const objetivo = d.anuncia_directo && d.fecha_objetivo;
  const no = d.sin_directo?.find(n => n.fecha === dia);
  const dudoso = d.tentativo || (d.confianza ?? 0) < 0.6;
  const partes = [];
  if (no) {
    partes.push("❌ Dijo que " + nombre + " no habría directo.");
    if (no.motivo) partes.push("Explicó que " + no.motivo + ".");
    else if (tipo === "motivo") partes.push("No tengo un motivo claro.");
  } else if (objetivo === dia) {
    partes.push(dudoso ? "🟡 Puede que haya directo " + nombre + ", pero no es seguro."
      : "📅 Anunció directo para " + nombre + ".");
    partes.push(...detalles(d, tipo));
  } else {
    partes.push("🤷 No tengo un anuncio claro para " + nombre + ".");
    if (objetivo && objetivo < dia && tipo === "resumen") partes.push("El anuncio para el " + bonita(objetivo) + " ya pasó.");
  }
  if (objetivo && objetivo > dia) {
    partes.push((dudoso ? "Posible directo el " : "📅 Anunció directo para el ") + bonita(objetivo) + ".");
    partes.push(...detalles(d, tipo));
  }
  return partes;
}
function fuente(d) {
  if (!d.fin_directo || !d.vod_url) return "";
  const fin = enMadrid(new Date(d.fin_directo));
  return "\n\nCierre del " + bonita(fin.hora < 6 ? sumar(fin.iso, -1) : fin.iso) + " · " + d.vod_url;
}
export function resumen(d, ahora = new Date()) {
  const hoy = enMadrid(ahora).iso;
  const siguiente = sumar(hoy, 1);
  const negado = dia => d.sin_directo?.some(n => n.fecha === dia);
  const dia = negado(hoy) || d.fecha_objetivo === hoy ? hoy : siguiente;
  const partes = plan(d, dia, dia === hoy ? "hoy" : "mañana", "resumen");
  if (dia === siguiente && !negado(dia) && !(d.fecha_objetivo >= dia)) {
    partes[0] = "No hay fecha clara para el próximo directo.";
  }
  if (dia === siguiente && d.fecha_objetivo > dia && !negado(dia)) partes.shift();
  return partes.join("\n") + fuente(d);
}

function horarioHabitual(inicios = {}) {
  const horas = Object.values(inicios).sort();
  if (horas.length < 5) return "";
  const cuartil = p => horas[Math.floor((horas.length - 1) * p)];
  return "🕒 En los últimos " + horas.length + " días con emisión, la franja central de inicio fue de " +
    cuartil(0.25) + " a " + cuartil(0.75) + " (Madrid). Es orientativo.";
}

export function responder(texto, datos, directo, ahora = new Date(), estado = {}) {
  if (directo) {
    const lineas = ["🔴 IlloJuan está en directo ahora", directo.title, directo.game_name && "🎮 " + directo.game_name];
    if (directo.started_at) {
      const minutos = Math.floor((ahora - new Date(directo.started_at)) / 60000);
      if (minutos >= 0) lineas.push("⏱️ Lleva " + Math.floor(minutos/60) + " h " + minutos%60 + " min en directo.");
    }
    return [...lineas.filter(Boolean), "https://www.twitch.tv/illojuan"].join("\n");
  }
  const t = normalizar(texto).slice(0, 300);
  if (["start","ayuda","help"].includes(t)) return "Pregúntame si abre hoy, a qué hora, a qué juega o por qué no abre. /horario muestra su franja habitual. /ultimo resume el cierre y /vod enlaza el vídeo.";
  const d = datos || {};
  const local = enMadrid(ahora);
  const [dia, nombre] = diaPreguntado(texto, local.iso);
  const hoy = dia === local.iso;
  const tipo = intencion(t);
  const fin = d.fin_directo && new Date(d.fin_directo);
  const pendiente = estado.pendiente && (!d.stream_id || estado.pendiente.stream_id !== d.stream_id);
  if (pendiente || (estado.en_directo && estado.stream_id !== d.stream_id)) {
    return "Ahora está desconectado. Aún no tengo el análisis del último cierre.";
  }
  if (t === "vod") return d.vod_url || "Aún no tengo un VOD.";
  const registrado = fecha => estado.inicios?.[fecha] ||
    (d.inicio_directo && enMadrid(new Date(d.inicio_directo)).iso === fecha);
  if (/\bayer\b/.test(t) && !t.includes("dijo")) {
    const ayer = sumar(local.iso, -1);
    const hora = registrado(ayer);
    if (hora) return "Ayer sí hizo directo" + (typeof hora === "string" ? " a las " + hora : "") + ".";
    return d.fecha_objetivo === ayer ? "Lo había anunciado para ayer, pero no tengo registrado que llegara a abrir."
      : "No tengo registrado un directo que empezara ayer.";
  }
  const habitual = horarioHabitual(estado.inicios);
  if (t === "horario" || /\b(suele|normalmente|habitual)\b/.test(t)) {
    return habitual || "Aún no tengo suficientes días registrados para estimar su horario.";
  }
  if (t === "ultimo" || t.includes("que dijo") || t.includes("resumen") || t === "ultimo directo") {
    if (fin && !/\b(hoy|manana|lunes|martes|miercoles|jueves|viernes|sabado|domingo)\b/.test(t)) return resumen(d, ahora);
  }
  if (hoy && registrado(dia)) {
    const actual = d.inicio_directo && enMadrid(new Date(d.inicio_directo)).iso === dia;
    return "📺 Hoy ya hizo directo y ha terminado." + (actual ? (d.titulo ? "\n" + d.titulo : "") + fuente(d) : "");
  }
  const previsto = d.anuncia_directo && d.fecha_objetivo === dia;
  if (hoy && local.hora*60 + local.minuto >= limite(previsto && d.hora) && !d.sin_directo?.some(n => n.fecha === dia)) {
    const reloj = [local.hora,local.minuto].map(x => String(x).padStart(2,"0")).join(":");
    return "🌙 Son las " + reloj + " en Madrid y sigue desconectado. Lo más probable es que hoy ya no abra." +
      (previsto ? "\nHabía anunciado directo para hoy, pero el plan pudo cambiar." : "") +
      "\nNo tengo confirmación de que haya cancelado.";
  }
  if (tipo === "resumen" && !previsto && d.fecha_objetivo > dia && !d.sin_directo?.some(n => n.fecha === dia)) {
    return plan(d, d.fecha_objetivo, "el " + bonita(d.fecha_objetivo), tipo).join("\n") + fuente(d);
  }
  const partes = plan(d, dia, nombre, tipo);
  if (tipo === "hora" && habitual && (!d.hora || d.fecha_objetivo < dia) && !d.sin_directo?.some(n => n.fecha === dia)) partes.push(habitual);
  if (tipo === "resumen" && !(d.fecha_objetivo >= dia) && !t.includes("dijo")) partes.push("No tengo una próxima fecha anunciada.");
  if (hoy) partes.unshift("Ahora está desconectado.");
  if (fin && (tipo === "motivo" || tipo === "resumen")) return partes.join("\n") + fuente(d);
  return partes.join("\n");
}
