import os
import unittest
from unittest.mock import patch

from src.archivo import pendientes
from src.vigilar import limitar_intentos, programar_archivo


class Archivo(unittest.TestCase):
    def test_margen_de_vod_en_curso(self):
        self.assertEqual(pendientes(1019, True, []), [])
        self.assertEqual(pendientes(1020, True, []), [[0, 900]])
        self.assertEqual(pendientes(1750, False, [{"inicio": 0, "fin": 900}]), [[900, 1750]])

    def test_completar_sin_huecos(self):
        plan = pendientes(17650, False, [])
        self.assertEqual(len(plan), 20)
        self.assertEqual(sum(f - i for i, f in plan), 17650)
        self.assertEqual(pendientes(17650, False, [{"inicio":i, "fin":f} for i,f in plan]), [])

    def test_reintentos(self):
        estado = {}
        plan = [{"vod":"1","inicio":0,"fin":900}]
        for t in (1000, 1700, 2400):
            self.assertEqual(limitar_intentos(estado, plan, t), plan)
            self.assertEqual(limitar_intentos(estado, plan, t+100), [])
        self.assertEqual(limitar_intentos(estado, plan, 3200), [])

    @patch.dict(os.environ, ARCHIVO_KEY="test")
    @patch("src.vigilar.telegram.enviar",return_value=True)
    @patch("src.archivo.llamar")
    def test_aviso_unico(self, llamar, enviar):
        llamar.side_effect = [{"partes":[{"inicio":0,"fin":900}]},{"texto":"resumen"}]
        d = {"vod_id":"4","inicio_directo":"1970-01-01T00:00:00Z","fin_directo":"1970-01-01T00:15:00Z"}
        estado = {}
        for _ in range(2):
            programar_archivo(estado, None, [], d, 1000)
        enviar.assert_called_once()
        self.assertEqual(estado["archivo_listo"],"4")
