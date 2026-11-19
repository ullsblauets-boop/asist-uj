"""Subida a YouTube con la API oficial (YouTube Data API v3).

La primera vez se abre el navegador para que autorices tu canal; el permiso
se guarda en Shorts/token.json y se renueva solo.
"""

from __future__ import annotations

import logging
import random
import time
from datetime import datetime
from pathlib import Path

from .agenda import rfc3339_utc

log = logging.getLogger("shorts")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


class YouTubeError(Exception):
    pass


class CuotaAgotada(YouTubeError):
    """Límite diario de la API o de subidas del canal: se reintenta mañana."""


class SinPermiso(YouTubeError):
    pass


def credenciales(p: dict, interactivo: bool):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token: Path = p["token"]
    creds = None
    if token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except Exception as e:
            log.warning("No se pudo renovar el permiso de YouTube (%s)", e)
    if not interactivo:
        raise SinPermiso("Falta conectar tu canal: abre Shorts.bat y elige «Conectar YouTube».")
    if not p["client_secret"].exists():
        raise SinPermiso(f"Falta el archivo de credenciales de Google en {p['client_secret']}. "
                         "Sigue la guía (shorts_auto/GUIA.md, paso 2).")
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(p["client_secret"]), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent",
                                  success_message="Listo. Ya puedes cerrar esta pestaña.")
    token.write_text(creds.to_json(), encoding="utf-8")
    return creds


def servicio(p: dict, interactivo: bool = False):
    from googleapiclient.discovery import build

    return build("youtube", "v3", credentials=credenciales(p, interactivo), cache_discovery=False)


def nombre_canal(yt) -> str:
    r = yt.channels().list(part="snippet", mine=True).execute()
    items = r.get("items") or []
    return items[0]["snippet"]["title"] if items else "(sin canal)"


def cuerpo(guion: dict, cfg: dict, publicar_en: datetime | None) -> dict:
    titulo = guion["titulo"].replace("<", "").replace(">", "")[:100]
    hashtags = " ".join(cfg.get("hashtags") or [])
    desc = guion.get("descripcion", "").strip()
    desc = f"{desc}\n\n{hashtags}".strip()[:4900].replace("<", "").replace(">", "")
    etiquetas, total = [], 0
    for e in guion.get("etiquetas", []):
        e = e.replace("<", "").replace(">", "").replace(",", " ").strip()
        if e and total + len(e) + 3 <= 450:
            etiquetas.append(e)
            total += len(e) + 3
    status = {
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": bool(cfg.get("contenido_sintetico")),
        "embeddable": True,
    }
    if publicar_en is not None:
        status["privacyStatus"] = "private"
        status["publishAt"] = rfc3339_utc(publicar_en)
    else:
        status["privacyStatus"] = cfg.get("privacidad", "public")
    return {
        "snippet": {
            "title": titulo,
            "description": desc,
            "tags": etiquetas,
            "categoryId": str(cfg.get("categoria_youtube", "27")),
            "defaultLanguage": "es",
            "defaultAudioLanguage": "es",
        },
        "status": status,
    }


def _motivo(e) -> str:
    try:
        import json

        return json.loads(e.content.decode())["error"]["errors"][0].get("reason", "")
    except Exception:
        return ""


def subir(yt, video: Path, body: dict) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
    resp, fallos = None, 0
    while resp is None:
        try:
            _, resp = req.next_chunk()
        except HttpError as e:
            motivo = _motivo(e)
            if motivo in ("quotaExceeded", "uploadLimitExceeded", "rateLimitExceeded", "dailyLimitExceeded"):
                raise CuotaAgotada(motivo) from e
            if e.resp.status in (500, 502, 503, 504) and fallos < 5:
                fallos += 1
                time.sleep(2 ** fallos + random.random())
                continue
            raise YouTubeError(f"YouTube ha rechazado el vídeo ({e.resp.status} {motivo})") from e
        except (OSError, TimeoutError) as e:
            if fallos >= 5:
                raise YouTubeError(f"fallo de conexión: {e}") from e
            fallos += 1
            time.sleep(2 ** fallos + random.random())
    if "id" not in resp:
        raise YouTubeError(f"respuesta inesperada: {resp}")
    return resp["id"]
