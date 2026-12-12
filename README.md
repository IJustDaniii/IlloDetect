# IlloDetect

Cuando **illojuan** termina un directo, este repo transcribe los últimos 3 minutos del VOD,
detecta si ha dicho cuándo es el siguiente y lo guarda. Un bot de Telegram contesta
«¿hoy hay directo?» con la cita literal.

Todo corre en GitHub Actions. Sin servidores y sin APIs de IA de pago.

## Cómo funciona

1. `vigilar.yml` (cada 5 min): mira en Twitch Helix si está en directo, guarda `state.json`
   solo si cambia y contesta los mensajes pendientes del bot.
2. Al pasar a offline lanza `procesar.yml`: espera, busca el VOD, baja solo el audio final
   (yt-dlp + ffmpeg), lo transcribe (faster-whisper `medium`), filtra frases por palabras clave
   y las interpreta con Qwen2.5-3B (llama.cpp). Si el modelo falla, usa solo reglas.
3. El resultado queda en `data/ultimo_directo.json` (sin audio ni transcripción completa).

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

**No es instantáneo**: lee los mensajes una vez por ejecución, y GitHub suele retrasar los
cron, así que la respuesta puede tardar desde unos minutos hasta más de media hora. Para
forzarla: *Actions → Vigilar directo y bot → Run workflow*.

## Límites

- Si illojuan no dice nada sobre el siguiente directo en los últimos 3 minutos, el bot lo dice.
- Whisper y el modelo pequeño se equivocan a veces: por eso se muestra la cita.
- Si el VOD está borrado, es solo para subs o Twitch bloquea yt-dlp, se reintenta y te avisa.
- GitHub desactiva los cron de repos sin actividad durante 60 días.
- El repo es público: `data/ultimo_directo.json` y los logs se pueden ver. No contienen claves,
  tu chat_id ni tus mensajes.

## Desarrollo

```powershell
python -m unittest -v
```

Ajustes por variables de entorno en `src/config.py`: `CANAL`, `MINUTOS`, `MODELO_WHISPER`,
`LLM_REPO`, `LLM_FICHERO`. Qwen2.5-3B tiene licencia *Qwen Research* (uso no comercial).
