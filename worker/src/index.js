import { archivo } from "./archivo.js";
export { Archivo } from "./archivo.js";
// Bot de Telegram por webhook. Contesta dentro de la propia respuesta HTTP,
// asi que no necesita el token del bot.
import { responder } from "./respuestas.js";

let tokenTwitch = null; // se reutiliza mientras viva la instancia

async function pedirToken(env) {
  const r = await fetch("https://id.twitch.tv/oauth2/token", {
    method: "POST", signal: AbortSignal.timeout(3000),
    body: new URLSearchParams({
      client_id: env.TWITCH_CLIENT_ID,
      client_secret: env.TWITCH_CLIENT_SECRET,
      grant_type: "client_credentials",
    }),
  });
  if (!r.ok) throw new Error(`Twitch token HTTP ${r.status}`);
  return (await r.json()).access_token;
}

async function directoActual(env) {
  for (let intento = 0; intento < 2; intento++) {
    tokenTwitch ??= await pedirToken(env);
    const r = await fetch(`https://api.twitch.tv/helix/streams?user_login=${encodeURIComponent(env.CANAL)}`, {
      signal: AbortSignal.timeout(3000),
      headers: { "Client-Id": env.TWITCH_CLIENT_ID, Authorization: `Bearer ${tokenTwitch}` },
    });
    if (r.status === 401) {
      tokenTwitch = null; // caducado: pide otro
      continue;
    }
    if (!r.ok) throw new Error(`Twitch HTTP ${r.status}`);
    return (await r.json()).data[0] ?? null;
  }
  throw new Error("Twitch rechaza el token");
}

async function leer(env, ruta) {
  const r = await fetch(`https://raw.githubusercontent.com/${env.REPO}/main/${ruta}`, {
    cf: { cacheTtl: 30 }, signal: AbortSignal.timeout(3500),
  });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`GitHub HTTP ${r.status}`);
  return r.json();
}

async function contestar(texto, env) {
  let directo;
  try {
    directo = await directoActual(env);
  } catch {
    return "⚠️ No he podido comprobar Twitch. Prueba de nuevo en un momento.";
  }
  if (directo) return responder(texto, null, directo);
  const [datos, estado] = await Promise.allSettled([
    leer(env, "data/ultimo_directo.json"), leer(env, "state.json"),
  ]);
  if (datos.status === "rejected") {
    return "Ahora está desconectado. No he podido consultar el último análisis.";
  }
  return responder(texto, datos.value, null, new Date(), estado.value || {});
}

export default {
  async fetch(peticion, env) {
    if (new URL(peticion.url).pathname === "/archivo") {
      if (!env.ARCHIVO_KEY || peticion.headers.get("Authorization") !== "Bearer " + env.ARCHIVO_KEY)
        return new Response(null,{status:403});
      const p = await peticion.json();
      if (!["estado","guardar","prueba"].includes(p.op)) return new Response(null,{status:400});
      return archivo(env,p);
    }
    // Solo Telegram conoce este secreto (se fija al registrar el webhook).
    if (!env.WEBHOOK_SECRET ||
        peticion.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("No autorizado", { status: 403 });
    }
    const mensaje = (await peticion.json().catch(() => null))?.message;
    // Solo mi chat. A los demas se les ignora en silencio.
    if (!mensaje?.text || String(mensaje.chat?.id) !== String(env.TELEGRAM_CHAT_ID).trim()) {
      return new Response("ok");
    }
    const texto = await contestar(mensaje.text, env);
    return Response.json({
      method: "sendMessage",
      chat_id: mensaje.chat.id,
      text: texto.slice(0, 4000),
      link_preview_options: { is_disabled: true },
    });
  },

  // Opcional: lanza el workflow cada 5 min, mas puntual que el cron de GitHub.
  async scheduled(_evento, env) {
    if (!env.GH_DISPATCH_TOKEN) return;
    const r = await fetch(`https://api.github.com/repos/${env.REPO}/actions/workflows/vigilar.yml/dispatches`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_DISPATCH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "illodetect-worker",
      },
      body: JSON.stringify({ ref: "main" }),
    });
    if (!r.ok) throw new Error(`No pude lanzar el workflow: HTTP ${r.status}`);
  },
};
