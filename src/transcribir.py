"""Transcripcion local en CPU con faster-whisper."""
from .config import MODELO_WHISPER


def transcribir(ruta):
    from faster_whisper import WhisperModel

    modelo = WhisperModel(MODELO_WHISPER, device="cpu", compute_type="int8")
    segmentos, _ = modelo.transcribe(
        str(ruta), language="es", beam_size=5, vad_filter=True, condition_on_previous_text=False
    )
    return " ".join(s.text.strip() for s in segmentos)
