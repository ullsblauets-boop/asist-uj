"""Ideas y guiones para los Shorts.

Con clave de Claude: se piden guiones nuevos, pasando los títulos ya usados
para no repetir. Sin clave (o si la API falla): se usa el banco de guiones.
"""

from __future__ import annotations

import logging
import os
import re
import unicodedata

from .banco import BANCO

log = logging.getLogger("shorts")

SYSTEM = """\
Eres guionista de YouTube Shorts en español de España. Escribes vídeos de
30 a 45 segundos que una voz sintética leerá en voz alta mientras el texto
aparece en pantalla, frase a frase.

Reglas de cada guion:
- «segmentos»: de 6 a 9 frases cortas (máximo 16 palabras cada una), entre
  70 y 110 palabras en total. Cada frase es lo que se lee y se ve a la vez.
- La primera frase es el gancho: sorprendente, concreta, menos de 12 palabras.
  Nada de «¿Sabías que...?» ni «Hoy te cuento».
- La última frase es una llamada breve a seguir el canal, con palabras variadas.
- Solo hechos sólidos y bien documentados. Si una cifra es aproximada, dilo
  («unos», «cerca de»). No exageres ni inventes estudios, fechas o cifras. Si
  un dato es discutido, no lo uses.
- Lenguaje natural para oírlo: números escritos como se leen con naturalidad,
  sin emojis, sin hashtags, sin abreviaturas raras, sin paréntesis.
- «titulo»: máximo 70 caracteres, atractivo pero honesto, sin emojis.
- «categoria»: 1 a 3 palabras que se muestran arriba (p. ej. «Dato curioso»).
- «descripcion»: 1 o 2 frases sobre el contenido, sin hashtags.
- «etiquetas»: de 5 a 10 palabras clave en minúsculas.
- «fuente»: dónde se puede comprobar el dato (organismo, artículo o libro).
Los guiones de un mismo lote deben tratar temas distintos entre sí."""

SCHEMA = {
    "type": "object",
    "properties": {
        "guiones": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "titulo": {"type": "string"},
                    "categoria": {"type": "string"},
                    "segmentos": {"type": "array", "items": {"type": "string"}},
                    "descripcion": {"type": "string"},
                    "etiquetas": {"type": "array", "items": {"type": "string"}},
                    "fuente": {"type": "string"},
                },
                "required": ["titulo", "categoria", "segmentos", "descripcion", "etiquetas", "fuente"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["guiones"],
    "additionalProperties": False,
}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def limpiar_guion(g: dict) -> dict | None:
    """Valida y arregla un guion. Devuelve None si no es aprovechable."""
    try:
        segs = [re.sub(r"\s+", " ", str(s)).strip() for s in g["segmentos"]]
        segs = [s for s in segs if s]
        titulo = re.sub(r"[<>]", "", str(g["titulo"])).strip()[:95]
    except (KeyError, TypeError):
        return None
    palabras = sum(len(s.split()) for s in segs)
    if not titulo or not 4 <= len(segs) <= 12 or not 35 <= palabras <= 170:
        return None
    return {
        "titulo": titulo,
        "categoria": str(g.get("categoria") or "Dato curioso").strip()[:30],
        "segmentos": segs,
        "descripcion": str(g.get("descripcion") or "").strip()[:1500],
        "etiquetas": [str(e).strip().lstrip("#") for e in g.get("etiquetas", []) if str(e).strip()][:12],
        "fuente": str(g.get("fuente") or "").strip(),
    }


def tiene_clave() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return bool(_clave_guardada())


def _clave_guardada() -> str | None:
    # Misma clave que UJI Study Assistant (Administrador de credenciales de Windows).
    try:
        from uji_sync.apikey import get_api_key

        return get_api_key()
    except Exception:
        return None


def _cliente():
    import anthropic

    key = _clave_guardada()
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


def con_claude(n: int, usados: list[str], cfg: dict, client=None) -> list[dict]:
    client = client or _cliente()
    recientes = "\n".join(f"- {t}" for t in usados[-150:]) or "(ninguno todavía)"
    prompt = (
        f"Tema del canal: {cfg['tema']}\n"
        f"Público: {cfg['publico']}\n\n"
        f"Escribe {n} guiones nuevos. Títulos ya publicados (no repitas el tema "
        f"ni el dato de ninguno):\n{recientes}"
    )
    resp = client.beta.messages.create(
        model=cfg.get("modelo") or "claude-opus-5-5",
        max_tokens=16000,
        system=SYSTEM,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        extra_body={"fallbacks": "default"},
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"respuesta de Claude no válida ({resp.stop_reason})")
    import json

    texto = next(b.text for b in resp.content if b.type == "text")
    return [g for g in map(limpiar_guion, json.loads(texto)["guiones"]) if g]


def del_banco(n: int, usados: list[str]) -> list[dict]:
    vistos = {normalizar(t) for t in usados}
    libres = [g for g in BANCO if normalizar(g["titulo"]) not in vistos]
    return [dict(g) for g in libres[:n]]


def nuevos_guiones(n: int, usados: list[str], cfg: dict, usar_ia: bool = True) -> list[dict]:
    """Devuelve hasta n guiones que no repiten títulos usados."""
    if n <= 0:
        return []
    vistos = {normalizar(t) for t in usados}
    res: list[dict] = []
    if usar_ia and tiene_clave():
        try:
            for g in con_claude(n, usados, cfg):
                if normalizar(g["titulo"]) not in vistos:
                    vistos.add(normalizar(g["titulo"]))
                    res.append(g)
            log.info("Claude ha escrito %d guiones", len(res))
        except Exception as e:  # sin conexión, clave no válida, límite de uso...
            log.warning("No se ha podido usar Claude (%s); uso el banco de guiones", e)
    if len(res) < n:
        res += [g for g in del_banco(n - len(res), list(usados) + [g["titulo"] for g in res])]
        if len(res) < n:
            log.warning("No quedan guiones nuevos en el banco: añade una clave de Claude")
    return res[:n]
