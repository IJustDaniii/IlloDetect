import unittest
from datetime import datetime

from src import fechas, respuestas, vigilar
from src.config import RAIZ, ZONA
from src.extraer import combinar, extraer, frases, limpieza_fiel
from src.procesar import id_de_url
from src.transcribir import unir_palabras
from src.twitch import segundos

# Sabado 12 de diciembre de 2026
NOCHE = datetime(2026, 12, 12, 22, 0, tzinfo=ZONA)
MADRUGADA = datetime(2026, 12, 13, 2, 0, tzinfo=ZONA)


def datos(texto, momento=NOCHE):
    return {"vod_url": "https://www.twitch.tv/videos/1", "fin_directo": momento.isoformat(),
            **extraer(texto, momento, usar_llm=False)}


class Fechas(unittest.TestCase):
    def test_relativas(self):
        self.assertEqual(fechas.menciones("Mañana hay directo", NOCHE)[0][0].day, 13)
        self.assertEqual(fechas.menciones("Pasado mañana", NOCHE)[0][0].day, 14)
        self.assertEqual(fechas.menciones("El lunes", NOCHE)[0][0].day, 14)

    def test_madrugada_y_franja(self):
        self.assertEqual(fechas.menciones("Mañana nos vemos", MADRUGADA)[0][0].day, 13)
        self.assertEqual(fechas.menciones("Me levanté por la mañana", NOCHE), [])

    def test_hora(self):
        self.assertEqual(fechas.hora("Nos vemos a las 6 de la tarde."), "a las 6 de la tarde")


class Extraccion(unittest.TestCase):
    def test_anuncio(self):
        d = datos("Qué buen rato. Mañana hay directo a las 6, gente. Adiós.")
        self.assertTrue(d["anuncia_directo"])
        self.assertEqual(d["fecha_objetivo"], "2026-12-13")
        self.assertIn("Mañana hay directo", d["cita_textual"])

    def test_negacion_y_otro_dia(self):
        d = datos("Mañana no hay directo, nos vemos el lunes.")
        self.assertEqual(d["sin_directo"][0]["fecha"], "2026-12-13")
        self.assertEqual(d["fecha_objetivo"], "2026-12-14")

    def test_solo_negacion(self):
        d = datos("Chavales, mañana no hay directo. Un beso.")
        self.assertFalse(d["anuncia_directo"])

    def test_final_real(self):
        # Frases del VOD 2955863720, que termino el sabado a la 01:08.
        d = datos("El domingo no, el domingo es que no estoy en mi casa, pero el mañana, sábado sí, "
                  "mañana GTA 6, ¿vale? Mañana, GTA 6, capítulo normal. No sé si mañana hacer más Easter eggs, "
                  "me flipó el otro día el directo. Entonces, lo mismo, mañana hacemos Easter eggs.",
                  datetime(2026, 12, 12, 1, 8, tzinfo=ZONA))
        self.assertEqual(d["fecha_objetivo"], "2026-12-12")
        self.assertEqual([x["fecha"] for x in d["sin_directo"]], ["2026-12-13"])
        self.assertIn("sábado sí", d["cita_textual"])
        self.assertEqual(d["tema"], "GTA 6")
        self.assertGreaterEqual(d["confianza"], 0.6)

    def test_final_sin_puntuacion(self):
        # Lo que devolvio large-v3-turbo para ese mismo final, casi sin puntos.
        texto = (RAIZ / "tests" / "datos" / "final_sin_puntuacion.txt").read_text(encoding="utf-8")
        d = datos(texto, datetime(2026, 12, 12, 1, 8, tzinfo=ZONA))
        self.assertEqual(d["fecha_objetivo"], "2026-12-12")
        self.assertEqual([x["fecha"] for x in d["sin_directo"]], ["2026-12-13"])
        self.assertLessEqual(len(d["cita_textual"].split()), 30)
        self.assertRegex(d["cita_textual"].lower(), "mañana|sábado")

    def test_pausas(self):
        self.assertEqual(unir_palabras([(0, 1, " Mañana"), (1.1, 2, " hay"), (3, 4, " Adiós")]),
                         "Mañana hay\n Adiós")

    def test_limpieza(self):
        cruda = "El domingo no, el domingo es que no estoy en mi casa, pero el mañana, sábado sí, mañana GTA 6, ¿vale?"
        buena = "El domingo no, es que no estoy en mi casa, pero mañana sábado sí: mañana GTA 6."
        self.assertTrue(limpieza_fiel(cruda, buena))
        self.assertTrue(limpieza_fiel(
            "yo mañana creo que va a haber stream mañana va a haber stream el domingo no, el domingo es que "
            "no estoy en mi casa pero el mañana sábado sí,",
            "Mañana va a haber stream, el domingo no, el sábado sí."))
        for mala in ("El domingo, es que no estoy en mi casa, pero mañana sábado sí: mañana GTA 6.",  # pierde 'domingo no'
                     buena + " A las seis.",  # inventa una hora
                     buena.replace("GTA 6", "Minecraft"),
                     "El sábado no, es que no estoy en mi casa, pero mañana domingo sí: mañana GTA 6."):
            self.assertFalse(limpieza_fiel(cruda, mala), mala)

    def test_nada(self):
        d = datos("Gracias por las subs. Un besazo enorme.")
        self.assertIsNone(d["anuncia_directo"])
        self.assertIsNone(d["cita_textual"])

    def test_llm_inventado_se_descarta(self):
        todas = frases("Gracias por todo. Un besazo.")
        falso = {"anuncia_directo": True, "cuando": "mañana", "tema": "Minecraft",
                 "cita_textual": "Mañana jugamos a Minecraft", "confianza": 1}
        self.assertIsNone(combinar(falso, None, {}, todas, NOCHE))


class Bot(unittest.TestCase):
    def test_hoy(self):
        d = datos("Mañana hay directo a las 6.")
        r = respuestas.responder("¿hay directo hoy?", d, None, datetime(2026, 12, 13, 12, tzinfo=ZONA))
        self.assertIn("Anunció directo", r)
        self.assertIn("A las 6", r)

    def test_anuncio_caducado(self):
        d = datos("Mañana hay directo.")
        r = respuestas.responder("hoy hay directo?", d, None, datetime(2026, 12, 20, 12, tzinfo=ZONA))
        self.assertIn("No tengo un anuncio claro", r)

    def test_sin_transcripcion(self):
        d = {**datos("Mañana hay directo, ¿vale?"), "cita_limpia": "Mañana hay directo."}
        r = respuestas.responder("hoy?", d, None, datetime(2026, 12, 13, 12, tzinfo=ZONA))
        self.assertNotIn("«", r)
        self.assertEqual(r.count("💬"), 0)
        self.assertNotIn("Literal", r)

    def test_no_con_proximo(self):
        d = datos("Mañana no hay directo, nos vemos el lunes.")
        domingo = datetime(2026, 12, 13, 12, tzinfo=ZONA)
        for r in (respuestas.responder("hoy hay directo?", d, None, domingo), respuestas.resumen(d, domingo)):
            self.assertIn("❌ Dijo que hoy no habría directo.", r)
            self.assertIn("📅 Anunció directo para el lunes 14 de diciembre.", r)

    def test_aviso_dice_si(self):
        d = datos("Mañana hay directo.")
        self.assertTrue(respuestas.resumen(d, NOCHE).startswith("📅 Anunció directo para mañana."))
        self.assertTrue(respuestas.resumen(d, datetime(2026, 12, 13, 1, tzinfo=ZONA))
                        .startswith("📅 Anunció directo para hoy."))

    def test_en_vivo(self):
        r = respuestas.responder("hay directo?", datos("Mañana hay directo."), {"title": "X"}, NOCHE)
        self.assertIn("en directo ahora", r)


class Vigilancia(unittest.TestCase):
    VODS = [{"id": "v2", "stream_id": "s2"}]

    def test_historial_madrid(self):
        lista = [{"id": "v2", "created_at": "2026-07-01T22:55:00Z"},
                 {"id": "v1", "created_at": "2026-07-01T22:15:00Z"},
                 {"id": "v0", "created_at": "2026-01-01T22:15:00Z"}]
        estado, _, _ = vigilar.decidir({}, None, lista, {"vod_id": "v2"}, 10_000)
        self.assertEqual(estado["inicios"], {"2026-07-02": "00:15", "2026-01-01": "23:15"})

    def test_fin_de_directo(self):
        estado, lanzar, _ = vigilar.decidir({"en_directo": True, "stream_id": "s2"}, None, self.VODS, {}, 10_000)
        self.assertEqual(lanzar, "s2")
        _, otra, _ = vigilar.decidir(estado, None, self.VODS, {}, 10_300)
        self.assertIsNone(otra)
        fin, otra, _ = vigilar.decidir(estado, None, self.VODS, {"stream_id": "s2", "vod_id": "v2"}, 10_600)
        self.assertIsNone(fin["pendiente"])
        self.assertEqual(fin["vod_procesado"], "v2")

    def test_se_rinde(self):
        estado = {"pendiente": {"stream_id": "s2", "intentos": 3, "lanzado": 0}}
        nuevo, lanzar, aviso = vigilar.decidir(estado, None, self.VODS, {}, 10_000)
        self.assertIsNone(lanzar)
        self.assertIn("no he podido", aviso)
        self.assertIsNone(vigilar.decidir(nuevo, None, self.VODS, {}, 20_000)[1])

    def test_utilidades(self):
        self.assertEqual(segundos("4h54m10s"), 17650)
        self.assertEqual(id_de_url("https://www.twitch.tv/videos/2955863720?t=1s"), "2955863720")


if __name__ == "__main__":
    unittest.main()
