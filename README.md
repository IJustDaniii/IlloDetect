# IlloDetect

IlloDetect vigila Twitch, prepara un índice de voz del último VOD de IlloJuan y responde en Telegram.
GitHub Actions procesa el audio y Cloudflare Workers AI ejecuta Llama 3.1 8B con el contexto de la conversación.

- `/resumen` cuenta qué pasó en el directo y qué planes mencionó.
- `/estado` indica cuánto audio se ha procesado. Puedes preguntar «¿Qué pasó en el minuto 45?» o «¿Y después?».
- `/olvida` elimina los últimos 12 intercambios del almacenamiento del bot. Los mensajes de Telegram permanecen en Telegram.
- `/ultimo` consulta el cierre, `/vod` enlaza el vídeo y `/horario` muestra cuándo suele empezar.

## Cómo funciona

1. `vigilar.yml` (cada 5 min): mira en Twitch Helix si está en directo, guarda `state.json`
   solo si cambia y contesta los mensajes pendientes del bot.
2. Al pasar a offline lanza `procesar.yml`: espera, busca el VOD, baja solo el audio final
   (yt-dlp + ffmpeg), lo transcribe (faster-whisper `large-v3-turbo`), filtra frases por palabras clave
   y las interpreta con Qwen2.5-3B (llama.cpp). Si el modelo falla, usa solo reglas.
3. En paralelo, `archivo.yml` usa faster-whisper small en tramos de 15 minutos. Si Twitch publica un VOD en curso, empieza con los tramos completos dejando dos minutos de margen. Si no, recupera el audio al cerrar. Los tramos ausentes se reintentan hasta tres veces.
4. Si el índice está listo al terminar el análisis del cierre se envía un informe conjunto. En caso contrario se avisa del cierre y se intenta enviar el resumen al completarse el índice durante las seis horas posteriores.
5. El resultado del cierre queda en `data/ultimo_directo.json` (sin audio ni transcripción completa).

Qwen también deja la cita legible (`cita_limpia`). Solo se acepta si no añade palabras con
contenido ni pierde días, horas o negaciones; si no pasa ese filtro, se conserva la literal solo para auditar el análisis
(que siempre queda guardada en `cita_textual`).

Las fechas las calcula Python a partir de la fecha del directo (hora de Madrid; antes de las
06:00 «mañana» se entiende como ese mismo día). La cita siempre sale de la transcripción.

## Configuración

1. **Twitch**: en <https://dev.twitch.tv/console/apps> crea una aplicación (tipo *Confidential*,
   redirect `http://localhost`). Copia el *Client ID* y genera un *Client Secret*.
2. **Telegram**: crea el bot con [@BotFather](https://t.me/BotFather) y **pulsa Start en tu bot**
   (si no, no puede escribirte). Tu chat_id te lo dice [@userinfobot](https://t.me/userinfobot).
3. En el repo, *Settings → Secrets and variables → Actions*, añade `TWITCH_CLIENT_ID`,
   `TWITCH_CLIENT_SECRET`, `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.
4. En la pestaña *Actions*, activa los workflows si GitHub lo pide.

## Probar sin esperar a un directo

*Actions → Procesar VOD (prueba manual) → Run workflow*, con la URL de un VOD (o vacío para
el último). Desde la terminal:

```powershell
gh workflow run procesar.yml -f vod_url=https://www.twitch.tv/videos/ID_DEL_VOD
```

Un VOD más antiguo que el guardado no sobrescribe los datos.

## El bot

Solo contesta a tu `TELEGRAM_CHAT_ID`. Entiende «¿hoy hay directo?», «¿y mañana?»,
«¿el lunes hay directo?», «¿qué dijo?», `/ultimo` y `/ayuda`.

Sin Cloudflare, lee los mensajes una vez por ejecución, y GitHub suele retrasar los cron:
la respuesta puede tardar desde unos minutos hasta más de media hora. Con el Worker de abajo
contesta en segundos.

## Respuesta instantánea (Cloudflare Worker, gratis)

`worker/` contiene el mismo bot en JavaScript. Telegram lo llama en cuanto escribes (webhook).
La detección y la transcripción siguen en GitHub.

1. Crea una cuenta en <https://dash.cloudflare.com/sign-up> y entra una vez en
   *Workers & Pages* para que se cree tu subdominio `workers.dev`. Allí ves el *Account ID*.
2. En <https://dash.cloudflare.com/profile/api-tokens> crea un token con la plantilla
   *Edit Cloudflare Workers*.
3. Añade en los Secrets del repo `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID`.
4. Opcional, para que la comprobación del directo sea puntual: crea un
   [token de GitHub *fine-grained*](https://github.com/settings/personal-access-tokens/new)
   solo para este repo, con permiso *Actions: Read and write*, y guárdalo como
   `GH_DISPATCH_TOKEN`. Caduca: renuévalo cuando GitHub te avise.
5. Configura `ARCHIVO_KEY` con 32 bytes aleatorios en GitHub Secrets. El despliegue copia la clave al Worker. El índice usa un Durable Object SQLite y el enlace AI de Workers.
6. *Actions → Desplegar bot en Cloudflare → Run workflow*. Para completar el VOD guardado, ejecuta *Analizar directo completo*.

El workflow publica el Worker, le copia las claves desde los Secrets y registra el webhook.
A partir de ahí el bot de GitHub se aparta solo. Para volver atrás hay que quitar el webhook
con [`deleteWebhook`](https://core.telegram.org/bots/api#deletewebhook) y borrar el Worker.

## Límites

- Si illojuan no dice nada sobre el siguiente directo en los últimos 3 minutos, el bot lo dice.
- Whisper y Qwen pueden equivocarse. Usa /vod para comprobar el original.
- Si el VOD está borrado, es solo para subs o Twitch bloquea yt-dlp, se reintenta y te avisa.
- GitHub desactiva los cron de repos sin actividad durante 60 días.
- El repo es público: `data/ultimo_directo.json` y los logs se pueden ver. No contienen claves,
  tu chat_id ni tus mensajes.

## Criterios de respuesta

- Twitch tiene prioridad sobre cualquier previsión. Si hay directo se muestran título, categoría, duración y enlace. Si falla la consulta, se indica el fallo.
- Desde las 21:30 en Madrid, sin emisión registrada ese día, el bot estima que probablemente ya no abra. Una hora anunciada igual o posterior retrasa el aviso hasta 30 minutos después de esa hora. Es una estimación al preguntar, sin aviso automático de cancelación.
- Qwen procesa el cierre en GitHub. Clasifica dudas y propone detalles que el código contrasta con la transcripción. Las correcciones posteriores pueden invalidar un anuncio anterior. Las citas no se envían a Telegram.
- Las consultas de estado usan Twitch y reglas. Para conversar, Cloudflare recibe la consulta, el historial recortado y fragmentos recuperados por texto y tiempo. La memoria y el índice de los tres VOD más recientes se almacenan en SQLite en Cloudflare. Las respuestas consultan el último VOD analizado. El audio temporal se descarta.
- Hay un presupuesto local diario estimado y cuotas gratuitas de [Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/). Si falla la inferencia, se mantienen las respuestas de estado. No se activan planes de pago. Solo se analiza voz, sin reconocimiento visual ni chat de Twitch.
- Se conserva el análisis del último VOD. /horario usa los percentiles 25 y 75 de la primera apertura diaria de los últimos 20 VOD públicos, con un mínimo de cinco días distintos. La ausencia de registro no demuestra una cancelación. /ultimo resume lo anunciado en el cierre.

## Desarrollo

Python 3.12 y Node.js 22 o superior. El Worker y los avisos de Python comparten el motor de respuestas de JavaScript mediante worker/cli.mjs.

```powershell
python -m unittest -v
```

Ajustes por variables de entorno en `src/config.py`: `CANAL`, `MINUTOS`, `MODELO_WHISPER`,
`LLM_REPO`, `LLM_FICHERO`. Qwen2.5-3B tiene licencia *Qwen Research* (uso no comercial).
