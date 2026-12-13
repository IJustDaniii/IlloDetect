"""Transcripcion local en CPU con faster-whisper."""
import wave

from .config import MODELO_WHISPER


def _leer_wav(ruta):
    """WAV mono a 16 kHz -> float32. Asi no dependemos del decodificador PyAV de faster-whisper."""
    import numpy as np

    with wave.open(str(ruta)) as w:
        crudo = w.readframes(w.getnframes())
    return np.frombuffer(crudo, dtype=np.int16).astype(np.float32) / 32768.0


PAUSA = 0.6  # segundos de silencio que separan dos frases


def unir_palabras(palabras):
    """[(inicio, fin, texto)] -> texto con un salto de linea en cada pausa."""
    trozos, fin_anterior = [], None
    for inicio, fin, texto in palabras:
        if fin_anterior is not None and inicio - fin_anterior >= PAUSA:
            trozos.append("\n")
        trozos.append(texto)
        fin_anterior = fin
    return "".join(trozos).strip()


def transcribir(ruta):
    from faster_whisper import WhisperModel

    modelo = WhisperModel(MODELO_WHISPER, device="cpu", compute_type="int8")
    segmentos, _ = modelo.transcribe(
        _leer_wav(ruta), language="es", beam_size=7, vad_filter=True,
        condition_on_previous_text=False, word_timestamps=True,
        hallucination_silence_threshold=2.0, hotwords="IlloJuan, Twitch, stream, directo",
    )
    return unir_palabras((p.start, p.end, p.word) for s in segmentos for p in s.words or [])
