"""Vídeo vertical 1080x1920: fondo animado, frase grande en el centro y barra de progreso.

Los fotogramas se dibujan con Pillow/numpy y se pasan a ffmpeg por tubería,
así no hace falta guardar miles de imágenes en disco.
"""

from __future__ import annotations

import hashlib
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .voz import ffmpeg_exe

W, H, FPS = 1080, 1920, 30
MARGEN = 90
APARICION = 0.18  # s de animación al entrar cada frase

# (color 1, color 2, acento)
PALETAS = [
    ((18, 24, 74), (92, 26, 120), (255, 214, 64)),
    ((8, 48, 64), (20, 110, 110), (255, 140, 90)),
    ((40, 12, 50), (150, 30, 70), (120, 230, 255)),
    ((12, 30, 30), (30, 90, 60), (250, 230, 90)),
    ((30, 20, 10), (130, 60, 20), (130, 220, 255)),
    ((10, 18, 40), (30, 70, 150), (255, 120, 170)),
]

FUENTES = [
    "C:/Windows/Fonts/ariblk.ttf",      # Arial Black
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def fuente(tam: int, preferida: str = "") -> ImageFont.FreeTypeFont:
    for f in ([preferida] if preferida else []) + FUENTES:
        if f and Path(f).exists():
            return ImageFont.truetype(f, tam)
    return ImageFont.load_default(size=tam)


def sin_emojis(texto: str) -> str:
    return re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F]", "", texto).strip()


def partir(texto: str, f: ImageFont.FreeTypeFont, ancho: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if f.getlength(prueba) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def capa_texto(texto: str, color, tam_max: int, fuente_cfg: str = "", max_lineas: int = 6) -> Image.Image:
    """Texto centrado con borde oscuro, en una imagen RGBA recortada a su tamaño."""
    texto = sin_emojis(texto)
    tam = tam_max
    while True:
        f = fuente(tam, fuente_cfg)
        lineas = partir(texto, f, W - 2 * MARGEN)
        if (len(lineas) <= max_lineas and all(f.getlength(l) <= W - 2 * MARGEN for l in lineas)) or tam <= 40:
            break
        tam -= 6
    alto_linea = int(tam * 1.18)
    borde = max(4, tam // 14)
    img = Image.new("RGBA", (W, alto_linea * len(lineas) + 2 * borde + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, linea in enumerate(lineas):
        d.text((W // 2, borde + i * alto_linea), linea, font=f, fill=color + (255,), anchor="ma",
               stroke_width=borde, stroke_fill=(0, 0, 0, 230))
    return img.crop(img.getbbox() or (0, 0, 1, 1))


def etiqueta(texto: str, acento, fuente_cfg: str = "") -> Image.Image:
    f = fuente(44, fuente_cfg)
    texto = sin_emojis(texto).upper()
    ancho = int(f.getlength(texto)) + 70
    img = Image.new("RGBA", (ancho, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, ancho - 1, 89), radius=45, fill=acento + (255,))
    d.text((ancho // 2, 45), texto, font=f, fill=(20, 20, 20, 255), anchor="mm")
    return img


class Fondo:
    """Degradado que se desplaza despacio, con manchas de luz suaves."""

    def __init__(self, c1, c2, semilla: int):
        self.c1 = np.array(c1, dtype=np.float32)
        self.c2 = np.array(c2, dtype=np.float32)
        self.w, self.h = W // 8, H // 8
        y, x = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self.x, self.y = x / self.w, y / self.h
        rng = np.random.default_rng(semilla)
        self.manchas = rng.uniform(0, 1, size=(3, 4))  # x, y, fase, velocidad

    def frame(self, t: float) -> Image.Image:
        k = 0.5 + 0.5 * np.sin(2.2 * (self.x * 0.6 + self.y) - t * 0.35)
        rgb = self.c1 + (self.c2 - self.c1) * k[..., None]
        luz = np.zeros_like(k)
        for mx, my, fase, vel in self.manchas:
            cx = mx + 0.25 * math.sin(t * (0.15 + 0.2 * vel) + fase * 6.28)
            cy = my + 0.2 * math.cos(t * (0.12 + 0.2 * vel) + fase * 6.28)
            luz += np.exp(-(((self.x - cx) * 1.8) ** 2 + ((self.y - cy) * 1.0) ** 2) * 9)
        rgb = rgb + luz[..., None] * 55
        pequeño = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
        return pequeño.resize((W, H), Image.BILINEAR).convert("RGBA")


def paleta_para(clave: str):
    n = int(hashlib.sha1(clave.encode()).hexdigest(), 16)
    return PALETAS[n % len(PALETAS)], n


def renderizar(guion: dict, wav: Path, tiempos: list[tuple[float, float]], duracion: float,
               salida: Path, cfg: dict) -> Path:
    (c1, c2, acento), semilla = paleta_para(guion["titulo"])
    fcfg = cfg.get("fuente", "")
    fondo = Fondo(c1, c2, semilla % 2**32)
    capas = [capa_texto(s, acento if i == 0 else (255, 255, 255), 112 if i == 0 else 96, fcfg)
             for i, s in enumerate(guion["segmentos"])]
    arriba = etiqueta(guion.get("categoria") or "Dato curioso", acento, fcfg)
    canal = cfg.get("nombre_canal") or ""
    abajo = capa_texto(canal, (235, 235, 235), 44, fcfg, 1) if canal else None
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 70))

    salida.parent.mkdir(parents=True, exist_ok=True)
    tmp = salida.with_name(salida.stem + ".parcial.mp4")
    cmd = [ffmpeg_exe(), "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
           "-movflags", "+faststart", "-shortest", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        total = math.ceil(duracion * FPS)
        actual = 0
        for i in range(total):
            t = i / FPS
            while actual + 1 < len(tiempos) and t >= tiempos[actual + 1][0]:
                actual += 1
            img = fondo.frame(t)
            img.alpha_composite(sombra)
            img.alpha_composite(arriba, ((W - arriba.width) // 2, 230))
            if abajo is not None:
                img.alpha_composite(abajo, ((W - abajo.width) // 2, H - 300))

            capa = capas[actual]
            # El gancho se ve desde el primer fotograma; el resto entra con animación.
            p = 1.0 if actual == 0 else min(1.0, max(0.0, (t - tiempos[actual][0]) / APARICION))
            if p > 0:
                e = 1 - (1 - p) ** 3  # entrada suave
                if e < 1:
                    esc = 0.86 + 0.14 * e
                    capa = capa.resize((max(1, int(capa.width * esc)), max(1, int(capa.height * esc))))
                    a = np.asarray(capa).copy()
                    a[..., 3] = (a[..., 3] * e).astype(np.uint8)
                    capa = Image.fromarray(a, "RGBA")
                y = int(H * 0.46 - capa.height / 2 + (1 - e) * 40)
                img.alpha_composite(capa, ((W - capa.width) // 2, y))

            d = ImageDraw.Draw(img)
            d.rounded_rectangle((MARGEN, H - 170, W - MARGEN, H - 158), radius=6, fill=(255, 255, 255, 70))
            x2 = MARGEN + int((W - 2 * MARGEN) * min(1.0, t / duracion))
            if x2 > MARGEN + 12:
                d.rounded_rectangle((MARGEN, H - 170, x2, H - 158), radius=6, fill=acento + (255,))
            proc.stdin.write(img.convert("RGB").tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="ignore")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg ha fallado: {err[-500:]}")
    except BaseException:
        proc.kill()
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(salida)
    return salida
