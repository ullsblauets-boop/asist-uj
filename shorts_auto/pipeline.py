"""Flujo completo: rellenar la cola de vídeos y subir los que tocan."""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path

from . import agenda, ideas, video, voz
from .config import load_json, paths, save_json

log = logging.getLogger("shorts")


def slug(texto: str) -> str:
    return ideas.normalizar(texto).replace(" ", "-")[:50] or "short"


def historial() -> list[dict]:
    return load_json(paths()["historial"], [])


def titulos_usados() -> list[str]:
    p = paths()
    usados = [h["titulo"] for h in historial()]
    for carpeta in list(p["cola"].iterdir()) + list(p["fallidos"].iterdir()):
        g = load_json(carpeta / "guion.json", None) if carpeta.is_dir() else None
        if g:
            usados.append(g["titulo"])
    return usados


def en_cola() -> list[Path]:
    """Carpetas con un vídeo terminado, de la más antigua a la más nueva."""
    return sorted(c for c in paths()["cola"].iterdir() if c.is_dir() and (c / "video.mp4").exists())


def crear_short(guion: dict, carpeta: Path, cfg: dict, sin_voz: bool = False) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    save_json(carpeta / "guion.json", guion)
    wav, tiempos, dur = voz.sintetizar(guion["segmentos"], carpeta, cfg["voz"], cfg["velocidad_voz"], sin_voz)
    if dur > 175:
        raise RuntimeError(f"el vídeo dura {dur:.0f} s; los Shorts no pueden pasar de 3 minutos")
    salida = video.renderizar(guion, wav, tiempos, dur, carpeta / "video.mp4", cfg)
    wav.unlink(missing_ok=True)
    log.info("Vídeo listo (%.0f s): %s", dur, guion["titulo"])
    return salida


def rellenar_cola(cfg: dict, cuantos: int | None = None, usar_ia: bool = True) -> int:
    p = paths()
    falta = cuantos if cuantos is not None else cfg["cola_minima"] - len(en_cola())
    if falta <= 0:
        return 0
    hechos = 0
    for guion in ideas.nuevos_guiones(falta, titulos_usados(), cfg, usar_ia):
        carpeta = p["cola"] / f"{datetime.now():%Y%m%d-%H%M%S}-{slug(guion['titulo'])}"
        try:
            crear_short(guion, carpeta, cfg)
            hechos += 1
        except Exception as e:
            log.error("No se ha podido crear «%s»: %s", guion["titulo"], e)
            destino = p["fallidos"] / carpeta.name
            if carpeta.exists():
                shutil.move(str(carpeta), str(destino))
            if isinstance(e, voz.VozError):
                break  # sin voz no tiene sentido seguir intentándolo hoy
    return hechos


def subir_pendientes(cfg: dict, maximo: int | None = None, yt=None) -> int:
    from . import youtube

    p = paths()
    hist = historial()
    ahora = datetime.now().astimezone()
    programados = [datetime.fromisoformat(h["publicar_en"]) for h in hist if h.get("publicar_en")]
    futuros = [d for d in programados if d > ahora]
    tope = cfg["videos_por_dia"] * max(1, cfg.get("dias_por_adelantado", 2))
    maximo = cfg["videos_por_dia"] if maximo is None else maximo
    if cfg.get("programar", True):
        maximo = min(maximo, tope - len(futuros))
    pendientes = en_cola()[:max(0, maximo)]
    if not pendientes:
        log.info("Nada que subir ahora (%d en cola, %d ya programados)", len(en_cola()), len(futuros))
        return 0

    yt = yt or youtube.servicio(p, interactivo=False)
    horas = agenda.huecos(programados, cfg["horas_publicacion"], ahora, len(pendientes)) \
        if cfg.get("programar", True) else [None] * len(pendientes)
    subidos = 0
    for carpeta, cuando in zip(pendientes, horas):
        guion = json.loads((carpeta / "guion.json").read_text(encoding="utf-8"))
        try:
            vid = youtube.subir(yt, carpeta / "video.mp4", youtube.cuerpo(guion, cfg, cuando))
        except youtube.CuotaAgotada as e:
            log.warning("Límite de YouTube alcanzado (%s); el resto se sube en la próxima ejecución", e)
            break
        except youtube.YouTubeError as e:
            log.error("Error al subir «%s»: %s", guion["titulo"], e)
            continue
        hist.append({
            "titulo": guion["titulo"],
            "video_id": vid,
            "url": f"https://youtube.com/shorts/{vid}",
            "publicar_en": cuando.isoformat() if cuando else None,
            "subido_en": datetime.now().astimezone().isoformat(timespec="seconds"),
            "carpeta": carpeta.name,
        })
        save_json(p["historial"], hist)
        shutil.move(str(carpeta), str(p["subidos"] / carpeta.name))
        cuando_txt = f"se publica el {cuando:%d/%m a las %H:%M}" if cuando else "publicado"
        log.info("Subido: %s → https://youtube.com/shorts/%s (%s)", guion["titulo"], vid, cuando_txt)
        subidos += 1
    return subidos


def diario(cfg: dict) -> None:
    """Lo que ejecuta la tarea programada cada día."""
    rellenar_cola(cfg)
    subir_pendientes(cfg)
    rellenar_cola(cfg)  # deja la reserva llena para mañana
