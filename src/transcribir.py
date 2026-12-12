"""Transcripcion local en CPU con faster-whisper."""
import wave

from .config import MODELO_WHISPER


def _leer_wav(ruta):
    """WAV mono a 16 kHz -> float32. Asi no dependemos del decodificador PyAV de faster-whisper."""
    import numpy as np

    with wave.open(str(ruta)) as w:
        crudo = w.readframes(w.getnframes())
    return np.frombuffer(crudo, dtype=np.int16).astype(np.float32) / 32768.0


def transcribir(ruta):
    from faster_whisper import WhisperModel

    modelo = WhisperModel(MODELO_WHISPER, device="cpu", compute_type="int8")
    segmentos, _ = modelo.transcribe(
        _leer_wav(ruta), language="es", beam_size=5, vad_filter=True, condition_on_previous_text=False
    )
    return " ".join(s.text.strip() for s in segmentos)
