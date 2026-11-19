"""Configuración y carpetas de trabajo.

Todo lo que se genera vive en la carpeta «Shorts/» junto al proyecto (o en
SHORTS_DIR si está definida). Esa carpeta no se sube nunca al repositorio:
contiene tus credenciales de YouTube y los vídeos.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS: dict = {
    # Qué tipo de canal es. Claude escribe los guiones a partir de esto.
    "tema": ("Datos curiosos y sorprendentes de ciencia, historia, naturaleza y el cuerpo "
             "humano, y trucos de estudio y memoria con base científica"),
    "publico": "estudiantes y curiosos hispanohablantes de 16 a 30 años",
    "nombre_canal": "",            # se muestra abajo en el vídeo; vacío = no se muestra
    "hashtags": ["#shorts", "#curiosidades", "#aprendeentiktok", "#sabiasque"],
    # Voz (https://speech.microsoft.com/portal/voicegallery): Alvaro (hombre) o Elvira (mujer)
    "voz": "es-ES-AlvaroNeural",
    "velocidad_voz": "+8%",
    # Publicación
    "videos_por_dia": 2,
    "horas_publicacion": ["13:30", "20:00"],   # hora local del PC
    "programar": True,              # True: sube en privado y YouTube lo publica a su hora
    "privacidad": "public",         # si programar=False: public / unlisted / private
    "cola_minima": 4,               # vídeos listos de reserva
    "dias_por_adelantado": 2,       # no programa más allá de esto
    "categoria_youtube": "27",      # 27 = Educación
    "contenido_sintetico": False,   # marca «contenido alterado o sintético» de YouTube
    # IA
    "modelo": "claude-opus-5-5",
    "fuente": "",                   # ruta a un .ttf propio (opcional)
}


def data_dir() -> Path:
    d = Path(os.environ.get("SHORTS_DIR") or ROOT / "Shorts")
    d.mkdir(parents=True, exist_ok=True)
    return d


def paths() -> dict[str, Path]:
    d = data_dir()
    p = {
        "base": d,
        "config": d / "config.json",
        "historial": d / "historial.json",
        "cola": d / "cola",
        "subidos": d / "subidos",
        "fallidos": d / "fallidos",
        "prueba": d / "prueba",
        "client_secret": d / "client_secret.json",
        "token": d / "token.json",
        "log": d / "registro.log",
    }
    for k in ("cola", "subidos", "fallidos"):
        p[k].mkdir(exist_ok=True)
    return p


def load_config() -> dict:
    path = paths()["config"]
    cfg = dict(DEFAULTS)
    if path.exists():
        try:
            cfg.update(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise SystemExit(f"Shorts/config.json tiene un error de formato: {e}")
    else:
        save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    paths()["config"].write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
