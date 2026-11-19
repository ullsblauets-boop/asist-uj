"""Voz en off: una pista WAV y el momento en que empieza y acaba cada frase.

Orden de preferencia:
  1. edge-tts: voces neuronales de Microsoft, gratis (necesita internet).
  2. Voces de Windows (pyttsx3), si edge-tts falla.
  3. Silencio, solo si se pide expresamente (vídeos de prueba).
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

log = logging.getLogger("shorts")

RATE = 44100
PAUSA = 0.22        # silencio entre frases (s)
INICIO = 0.25       # silencio al empezar
FINAL = 0.9         # silencio al acabar (deja ver la última frase)


class VozError(Exception):
    pass


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which("ffmpeg")
        if not exe:
            raise VozError("No encuentro ffmpeg. Ejecuta «Instalar Shorts.bat».")
        return exe


def a_pcm(origen: Path) -> np.ndarray:
    """Decodifica cualquier audio a PCM mono 16 bits a 44,1 kHz."""
    out = subprocess.run(
        [ffmpeg_exe(), "-v", "error", "-i", str(origen), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
        capture_output=True, check=False,
    )
    if out.returncode != 0 or not out.stdout:
        raise VozError(f"no se pudo leer el audio: {out.stderr.decode(errors='ignore')[-300:]}")
    return np.frombuffer(out.stdout, dtype=np.int16)


def recortar_silencio(pcm: np.ndarray, umbral: int = 350) -> np.ndarray:
    idx = np.flatnonzero(np.abs(pcm) > umbral)
    if idx.size == 0:
        return pcm
    a, b = max(0, idx[0] - int(0.03 * RATE)), min(pcm.size, idx[-1] + int(0.08 * RATE))
    return pcm[a:b]


def _edge(texto: str, destino: Path, voz: str, velocidad: str) -> None:
    import edge_tts

    async def go():
        await edge_tts.Communicate(texto, voz, rate=velocidad).save(str(destino))

    asyncio.run(go())


def _windows(texto: str, destino: Path) -> None:
    import pyttsx3

    eng = pyttsx3.init()
    for v in eng.getProperty("voices"):
        if "spanish" in (v.name or "").lower() or "es" in str(getattr(v, "languages", "")).lower():
            eng.setProperty("voice", v.id)
            break
    eng.setProperty("rate", 185)
    eng.save_to_file(texto, str(destino))
    eng.runAndWait()


def frase_a_pcm(texto: str, carpeta: Path, n: int, voz: str, velocidad: str) -> np.ndarray:
    errores = []
    for intento in range(3):
        mp3 = carpeta / f"_voz{n}.mp3"
        try:
            _edge(texto, mp3, voz, velocidad)
            if mp3.exists() and mp3.stat().st_size > 0:
                return recortar_silencio(a_pcm(mp3))
        except Exception as e:
            errores.append(f"edge-tts: {e}")
        finally:
            mp3.unlink(missing_ok=True)
    wav = carpeta / f"_voz{n}.wav"
    try:
        _windows(texto, wav)
        if wav.exists() and wav.stat().st_size > 1000:
            return recortar_silencio(a_pcm(wav))
    except Exception as e:
        errores.append(f"voz de Windows: {e}")
    finally:
        wav.unlink(missing_ok=True)
    raise VozError("no se pudo generar la voz (" + "; ".join(errores[-2:]) + ")")


def silencio_para(texto: str) -> np.ndarray:
    # ~2,6 palabras por segundo, como una lectura normal
    dur = max(1.4, len(texto.split()) / 2.6)
    return np.zeros(int(dur * RATE), dtype=np.int16)


def sintetizar(segmentos: list[str], carpeta: Path, voz: str, velocidad: str,
               sin_voz: bool = False) -> tuple[Path, list[tuple[float, float]], float]:
    """Crea voz.wav. Devuelve (ruta, [(inicio, fin) por frase], duración total)."""
    carpeta.mkdir(parents=True, exist_ok=True)
    piezas = [np.zeros(int(INICIO * RATE), dtype=np.int16)]
    tiempos = []
    t = INICIO
    for n, texto in enumerate(segmentos):
        pcm = silencio_para(texto) if sin_voz else frase_a_pcm(texto, carpeta, n, voz, velocidad)
        dur = pcm.size / RATE
        tiempos.append((t, t + dur))
        piezas += [pcm, np.zeros(int(PAUSA * RATE), dtype=np.int16)]
        t += dur + PAUSA
    piezas.append(np.zeros(int(FINAL * RATE), dtype=np.int16))
    audio = np.concatenate(piezas)
    ruta = carpeta / "voz.wav"
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(audio.tobytes())
    return ruta, tiempos, audio.size / RATE
