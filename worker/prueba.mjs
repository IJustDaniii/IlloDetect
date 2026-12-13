// Ejecuta el Worker con Twitch y GitHub simulados. Lo usa tests/test_worker.py.
// Entrada (stdin): {"casos": [{texto, datos, directo, ahora}]}
import { readFileSync } from "node:fs";
import worker from "./src/index.js";
import { responder } from "./src/respuestas.js";

const entrada = JSON.parse(readFileSync(0, "utf-8"));
const respuestas = entrada.casos.map((c) => responder(c.texto, c.datos, c.directo, new Date(c.ahora)));

const llamadas = [];
globalThis.fetch = async (url) => {
  llamadas.push(String(url));
  if (String(url).includes("oauth2")) return Response.json({ access_token: "t" });
  if (String(url).includes("helix")) return Response.json({ data: [] });
  if (String(url).includes("raw.githubusercontent")) return new Response("", { status: 404 });
  return new Response(null, { status: 204 });
};
const env = { WEBHOOK_SECRET: "s", TELEGRAM_CHAT_ID: "7", CANAL: "illojuan", REPO: "a/b" };
const pedir = async (secreto, chat) => {
  const r = await worker.fetch(new Request("https://x/", {
    method: "POST",
    headers: { "X-Telegram-Bot-Api-Secret-Token": secreto },
    body: JSON.stringify({ message: { chat: { id: chat }, text: "hay directo?" } }),
  }), env);
  return { estado: r.status, cuerpo: await r.text() };
};
const sinSecreto = await pedir("mal", 7);
const ajeno = await pedir("s", 8);
const mio = await pedir("s", 7);
await worker.scheduled({}, env);
const sinToken = llamadas.filter((u) => u.includes("dispatches")).length;
await worker.scheduled({}, { ...env, GH_DISPATCH_TOKEN: "g" });
const conToken = llamadas.filter((u) => u.includes("dispatches")).length;

globalThis.fetch = async () => new Response(null, {status:503});
const fallo = JSON.parse((await pedir("s", 7)).cuerpo).text;
globalThis.fetch = async url => String(url).includes("helix")
  ? Response.json({data:[{title:"En vivo"}]}) : new Response(null, {status:503});
const vivo = JSON.parse((await pedir("s", 7)).cuerpo).text;
process.stdout.write(JSON.stringify({ respuestas, fallo, vivo, sinSecreto, ajeno, mio, sinToken, conToken }));
