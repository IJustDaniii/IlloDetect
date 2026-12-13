import { readFileSync } from "node:fs";
import { responder, resumen } from "./src/respuestas.js";

const casos = JSON.parse(readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(casos.map(c => c.resumen
  ? resumen(c.datos, new Date(c.ahora))
  : responder(c.texto, c.datos, c.directo, new Date(c.ahora), c.estado))));
