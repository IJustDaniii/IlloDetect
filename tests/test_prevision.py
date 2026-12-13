import unittest
from datetime import datetime
from unittest.mock import patch

from src.config import ZONA
from src.extraer import extraer
from src.respuestas import responder


def sabado(hora, minuto=0):
    return datetime(2026, 12, 12, hora, minuto, tzinfo=ZONA)


class Prevision(unittest.TestCase):
    def setUp(self):
        self.d = {
            "inicio_directo": "2026-12-11T19:14:15+00:00", "fin_directo": "2026-12-12T00:08:25+00:00",
            "vod_url": "https://www.twitch.tv/videos/2955863720", "stream_id": "anterior",
            "anuncia_directo": True, "fecha_objetivo": "2026-12-12", "tema": "GTA 6", "confianza": 0.7,
            "sin_directo": [{"fecha": "2026-12-13", "motivo": "estará fuera de casa"}],
        }

    def test_ayer_y_horarios(self):
        domingo = datetime(2026, 12, 13, 12, tzinfo=ZONA)
        self.assertIn("anunciado para ayer", responder("¿Ayer hubo directo?", self.d, None, domingo))
        estado = {"inicios": {f"2026-12-{i:02}": f"{i+8}:30" for i in range(8,13)}}
        self.assertIn("20:30", responder("¿Ayer hubo directo?", self.d, None, domingo, estado))
        self.assertIn("17:30 a 19:30", responder("/horario", self.d, None, domingo, estado))

    def test_sabado(self):
        self.assertIn("GTA 6", responder("hoy", self.d, None, sabado(21,29)))
        tarde = responder("hoy", self.d, None, sabado(21,30))
        self.assertIn("probable", tarde)
        self.assertNotIn("GTA", tarde)
        self.assertIn("fuera de casa", responder("mañana", self.d, None, sabado(22)))

    def test_hora_posterior(self):
        for hora in ("a las 22:00", "a las diez de la noche"):
            d = dict(self.d, hora=hora)
            self.assertNotIn("probable", responder("hoy", d, None, sabado(22,29)))
            self.assertIn("probable", responder("hoy", d, None, sabado(22,30)))

    def test_emitio(self):
        d = dict(self.d, inicio_directo=sabado(18).isoformat(), fin_directo=sabado(21).isoformat())
        self.assertIn("ya hizo", responder("hoy", d, None, sabado(22)))

    def test_vivo_siempre_gana(self):
        for pregunta in ("mañana", "/ultimo", "hoy", "¿qué dijo?"):
            r = responder(pregunta, self.d, {"title":"En vivo", "started_at":sabado(20).isoformat()}, sabado(22))
            self.assertIn("2 h 0 min", r)
            self.assertNotRegex(r, "GTA|mañana|domingo|probable|cierre")

    def test_pendiente(self):
        r = responder("hoy", self.d, None, sabado(22), {"pendiente":{"stream_id":"nuevo"}})
        self.assertIn("análisis", r)
        self.assertNotIn("GTA", r)

    def test_duda(self):
        d = extraer("Puede que mañana haya directo.", sabado(20), False)
        self.assertTrue(d["tentativo"])
        self.assertIn("no es seguro", responder("mañana", d, None, sabado(20)))

    def test_rectifica(self):
        a, b = "Mañana hay directo.", "Mañana no hay directo."
        self.assertFalse(extraer(a+" "+b, sabado(20), False)["anuncia_directo"])
        d = extraer(b+" "+a, sabado(20), False)
        self.assertTrue(d["anuncia_directo"])
        self.assertFalse(d["sin_directo"])

    def test_opcion_no_es_promesa(self):
        d = extraer("Mañana hay directo. Entonces lo mismo, mañana hacemos easter eggs ¿sabes?", sabado(20), False)
        self.assertEqual(d["actividad"], "hacer easter eggs")
        self.assertIn("posibilidad", responder("mañana", d, None, sabado(20)))

    def test_detalles_verificados(self):
        texto = "Mañana hay directo para jugar a Minecraft."
        with patch("src.extraer.limpiar", return_value=None), patch("src.extraer.llm", return_value={
            "anuncia_directo":True, "cita_textual":texto, "tema":"Fortnite",
            "actividad":"jugar a Minecraft", "tentativo":True, "cuando":"a las 22:00"
        }):
            d = extraer(texto, sabado(20))
        self.assertIsNone(d["tema"])
        self.assertIsNone(d["hora"])
        self.assertEqual(d["actividad"], "jugar a Minecraft")
        self.assertTrue(d["tentativo"])
