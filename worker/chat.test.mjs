import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { Archivo } from "./src/archivo.js";
import {buscar, cobertura, instante} from "./src/chat.js";

function crear() {
  const conexion = new DatabaseSync(":memory:");
  const memoria = new Map();
  const storage = {
    sql: {exec(q,...args) {
      const rows = conexion.prepare(q).all(...args);
      return {toArray:()=>rows};
    }},
    transactionSync: f=>f(), put:(k,v)=>memoria.set(k,v),get:k=>memoria.get(k),delete:k=>memoria.delete(k)
  };
  const prompts = [];
  const env = {AI:{async run(model,{messages}) {
    prompts.push(messages);
    return {response:"Prueba."};
  }}};
  return {db:new Archivo({storage},env),memoria,prompts};
}

const datos = {vod_id:"101",inicio_directo:"2026-01-02T18:00:00Z",fin_directo:"2026-01-02T18:15:00Z",vod_url:"https://www.twitch.tv/videos/101"};

test("Recupera audio por palabra y marca temporal sin mezclar directos", async ()=>{
  const {db} = crear();
  await db.guardar({vod:"101",inicio:0,fin:900,lineas:[[90,"Jugando con Andrés"],[540,"Madrid de noche"]]});
  assert.equal(buscar(db.sql,"101","¿Qué dijo Andrés?",[])[0].inicio,90);
  assert.equal(buscar(db.sql,"101","minuto 9",[])[0].inicio,540);
  assert.equal(buscar(db.sql,"102","Andrés",[]).length,0);
  assert.equal(instante("1:30:15"),5415);
  assert.equal(buscar(db.sql,"101","¿Y después?",[{role:"user",content:"minuto 7"}])[0].inicio,540);
  assert.equal(cobertura([{inicio:0,fin:900},{inicio:1800,fin:2000}],2000),false);
  const r = await db.turno({texto:"¿Qué pasó en el minuto 9?",datos});
  assert.match(r.texto,/t=540s/);
});

test("Recuerda, deduplica actualizaciones de Telegram y olvida",async ()=>{
  const {db,memoria,prompts} = crear();
  await db.turno({texto:"¿Con quién jugó?",datos,id:1});
  assert.equal((await db.turno({texto:"¿Con quién jugó?",datos,id:1})).duplicado,true);
  await db.turno({texto:"¿Y después?",datos,id:2});
  assert.equal(prompts.at(-1)[1].content,"¿Con quién jugó?");
  await db.turno({texto:"/olvida"});
  assert.equal(memoria.has("chat"),false);
});

test("El estado de Twitch prevalece y no requiere inferencia",async ()=>{
  const {db,prompts} = crear();
  const r = await db.turno({texto:"¿Hay directo hoy?",datos,directo:{title:"Jugando"}});
  assert.match(r.texto,/Jugando/);
  assert.equal(prompts.length,0);
});