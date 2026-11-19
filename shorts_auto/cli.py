"""Órdenes: python -m shorts_auto <orden>   (sin orden, se abre un menú)."""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .config import ROOT, load_config, paths

log = logging.getLogger("shorts")


def _logging() -> None:
    p = paths()
    log.setLevel(logging.INFO)
    if not log.handlers:
        fh = logging.FileHandler(p["log"], encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M"))
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(fh)
        log.addHandler(sh)


def cmd_conectar(cfg, args) -> int:
    from . import youtube

    yt = youtube.servicio(paths(), interactivo=True)
    print(f"Conectado al canal: {youtube.nombre_canal(yt)}")
    return 0


def cmd_prueba(cfg, args) -> int:
    from . import ideas, pipeline

    guiones = ideas.nuevos_guiones(1, [], cfg, usar_ia=args.ia)
    carpeta = paths()["prueba"] / f"{datetime.now():%Y%m%d-%H%M%S}"
    ruta = pipeline.crear_short(guiones[0], carpeta, cfg, sin_voz=args.sin_voz)
    print(f"\nVídeo de prueba (no se sube): {ruta}")
    if os.name == "nt":
        os.startfile(ruta)  # type: ignore[attr-defined]
    return 0


def cmd_generar(cfg, args) -> int:
    from . import pipeline

    n = pipeline.rellenar_cola(cfg, args.n, usar_ia=not args.sin_ia)
    print(f"{n} vídeos nuevos en la cola ({len(pipeline.en_cola())} en total).")
    return 0


def cmd_subir(cfg, args) -> int:
    from . import pipeline

    pipeline.subir_pendientes(cfg, args.n)
    return 0


def cmd_diario(cfg, args) -> int:
    from . import pipeline

    log.info("--- Ejecución diaria ---")
    try:
        pipeline.diario(cfg)
    except Exception as e:
        log.error("La ejecución diaria ha fallado: %s", e)
        return 1
    return 0


def cmd_estado(cfg, args) -> int:
    from . import ideas, pipeline

    p = paths()
    ahora = datetime.now().astimezone()
    hist = pipeline.historial()
    print(f"Carpeta de trabajo: {p['base']}")
    print(f"Canal de YouTube: {'conectado' if p['token'].exists() else 'SIN CONECTAR'}")
    print(f"Claude: {'clave encontrada' if ideas.tiene_clave() else 'sin clave (se usa el banco de guiones)'}")
    print(f"Publicación: {cfg['videos_por_dia']} al día a las {', '.join(cfg['horas_publicacion'])}")
    cola = pipeline.en_cola()
    print(f"\nEn cola ({len(cola)}):")
    for c in cola:
        print(f"  · {c.name}")
    futuros = [h for h in hist if h.get("publicar_en") and datetime.fromisoformat(h["publicar_en"]) > ahora]
    print(f"\nProgramados ({len(futuros)}):")
    for h in futuros:
        print(f"  · {datetime.fromisoformat(h['publicar_en']):%d/%m %H:%M}  {h['titulo']}  {h['url']}")
    print(f"\nSubidos en total: {len(hist)}")
    return 0


def cmd_clave(cfg, args) -> int:
    import getpass

    key = getpass.getpass("Pega tu clave de API de Claude (no se verá al escribir): ").strip()
    if not key:
        return 1
    try:
        from uji_sync.apikey import set_api_key

        ok = set_api_key(key)
    except Exception:
        ok = False
    print("Clave guardada en el Administrador de credenciales." if ok else "No se pudo guardar la clave.")
    return 0 if ok else 1


def cmd_programar(cfg, args) -> int:
    if os.name != "nt":
        print("La tarea diaria automática solo se crea en Windows. En otros sistemas usa cron con:")
        print(f"  cd {ROOT} && {sys.executable} -m shorts_auto diario")
        return 1
    bat = ROOT / "Shorts.bat"
    r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", "Shorts automaticos",
                        "/ST", args.hora, "/TR", f'"{bat}" diario'], capture_output=True, text=True)
    print(r.stdout or r.stderr)
    if r.returncode == 0:
        print(f"Cada día a las {args.hora} se generarán y programarán tus Shorts "
              "(el PC tiene que estar encendido y con tu sesión iniciada).")
    return r.returncode


def menu(cfg) -> int:
    opciones = [
        ("Conectar mi canal de YouTube", "conectar", []),
        ("Crear un vídeo de prueba (no se sube)", "prueba", []),
        ("Generar y programar los de hoy ahora", "diario", []),
        ("Ver estado", "estado", []),
        ("Activar la tarea diaria automática (10:00)", "programar", []),
        ("Guardar mi clave de Claude", "clave", []),
    ]
    while True:
        print("\n=== Shorts automáticos ===")
        for i, (txt, _, _) in enumerate(opciones, 1):
            print(f"  {i}. {txt}")
        print("  0. Salir")
        elegido = input("> ").strip()
        if elegido in ("0", ""):
            return 0
        if elegido.isdigit() and 1 <= int(elegido) <= len(opciones):
            _, orden, extra = opciones[int(elegido) - 1]
            try:
                main([orden, *extra])
            except Exception as e:
                print(f"Error: {e}")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="shorts_auto", description="YouTube Shorts automáticos")
    sub = ap.add_subparsers(dest="orden")
    sub.add_parser("conectar", help="autorizar tu canal de YouTube (abre el navegador)")
    s = sub.add_parser("prueba", help="crear un vídeo de prueba sin subirlo")
    s.add_argument("--sin-voz", action="store_true", help="sin voz (para probar sin internet)")
    s.add_argument("--ia", action="store_true", help="pedir el guion a Claude en vez del banco")
    s = sub.add_parser("generar", help="crear vídeos para la cola")
    s.add_argument("-n", type=int, default=None, help="cuántos (por defecto, hasta llenar la reserva)")
    s.add_argument("--sin-ia", action="store_true", help="usar solo el banco de guiones")
    s = sub.add_parser("subir", help="subir y programar vídeos de la cola")
    s.add_argument("-n", type=int, default=None)
    sub.add_parser("diario", help="generar + subir (lo que hace la tarea diaria)")
    sub.add_parser("estado", help="ver cola, programados y configuración")
    sub.add_parser("clave", help="guardar la clave de API de Claude")
    s = sub.add_parser("programar", help="crear la tarea diaria de Windows")
    s.add_argument("--hora", default="10:00")
    return ap


def main(argv: list[str] | None = None) -> int:
    _logging()
    cfg = load_config()
    args = parser().parse_args(argv)
    if not args.orden:
        return menu(cfg)
    return globals()[f"cmd_{args.orden}"](cfg, args)
