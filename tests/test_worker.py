"""El Worker (JavaScript) debe contestar exactamente igual que el bot en Python."""
import json
import shutil
import subprocess
import unittest
from datetime import datetime

from src import respuestas
from src.config import RAIZ, ZONA
from src.extraer import extraer

DICHOS = [
    ("Mañana hay directo a las 6.", 22),
    ("El domingo no, pero mañana sábado sí, mañana GTA 6.", 1),
    ("Chavales, mañana no hay directo.", 22),
    ("Gracias por las subs.", 22),
    ("No sé, el lunes ya veremos qué hacemos con el directo.", 22),
]
PREGUNTAS = ["¿hoy hay directo?", "¿y mañana?", "pasado mañana?", "¿el domingo hay directo?",
             "el lunes", "¿qué dijo?", "/ultimo", "/start", "por la mañana hay directo?"]
MOMENTOS = [datetime(2026, 12, 12, 17, tzinfo=ZONA), datetime(2026, 12, 13, 0, 30, tzinfo=ZONA),
            datetime(2026, 12, 20, 12, tzinfo=ZONA), datetime(2026, 12, 12, 21, 30, tzinfo=ZONA)]
VIVO = {"title": "T", "game_name": "G", "user_login": "illojuan"}


def casos():
    conjuntos = [{}]
    for texto, hora in DICHOS:
        fin = datetime(2026, 12, 12, hora, tzinfo=ZONA)
        conjuntos.append({"vod_url": "https://www.twitch.tv/videos/1", "fin_directo": fin.isoformat(),
                          **extraer(texto, fin, usar_llm=False)})
    negado = conjuntos[3]
    conjuntos.append({**negado, "cita_limpia": "Limpia.",
                      "sin_directo": [{**n, "cita_limpia": "Otra."} for n in negado["sin_directo"]]})
    conjuntos.append({**conjuntos[1], "cita_limpia": "Mañana hay directo."})
    for datos in conjuntos:
        for pregunta in PREGUNTAS:
            for ahora in MOMENTOS:
                for directo in (None, VIVO):
                    yield {"texto": pregunta, "datos": datos or None, "directo": directo,
                           "ahora": ahora.isoformat()}


@unittest.skipUnless(shutil.which("node"), "hace falta Node")
class Worker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.casos = list(casos())
        r = subprocess.run(["node", str(RAIZ / "worker" / "prueba.mjs")], input=json.dumps({"casos": cls.casos}),
                           capture_output=True, encoding="utf-8", check=True)
        cls.salida = json.loads(r.stdout)

    def test_mismas_respuestas_que_python(self):
        self.assertEqual(self.salida["respuestas"], respuestas.lote(self.casos))

    def test_solo_telegram_y_solo_mi_chat(self):
        self.assertEqual(self.salida["sinSecreto"]["estado"], 403)
        self.assertEqual(self.salida["ajeno"]["cuerpo"], "ok")
        mio = json.loads(self.salida["mio"]["cuerpo"])
        self.assertEqual((mio["method"], mio["chat_id"]), ("sendMessage", 7))

    def test_fallos_de_red(self):
        self.assertIn("comprobar Twitch", self.salida["fallo"])
        self.assertNotIn("desconectado", self.salida["fallo"])
        self.assertIn("en directo ahora", self.salida["vivo"])

    def test_cron_solo_con_token(self):
        self.assertEqual((self.salida["sinToken"], self.salida["conToken"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
