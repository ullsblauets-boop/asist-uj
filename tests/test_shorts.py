from datetime import datetime, timedelta

import pytest

from shorts_auto import agenda, ideas, youtube
from shorts_auto.banco import BANCO

CFG = {"hashtags": ["#shorts"], "categoria_youtube": "27", "contenido_sintetico": False,
       "privacidad": "public", "tema": "x", "publico": "y"}


@pytest.fixture(autouse=True)
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("SHORTS_DIR", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(ideas, "_clave_guardada", lambda: None)
    return tmp_path


def test_banco_valido():
    titulos = [ideas.normalizar(g["titulo"]) for g in BANCO]
    assert len(set(titulos)) == len(titulos)
    for g in BANCO:
        assert ideas.limpiar_guion(g) is not None, g["titulo"]
        assert g["fuente"]


def test_no_repite_titulos():
    usados = [BANCO[0]["titulo"].upper()]  # mayúsculas: debe reconocerlo igual
    res = ideas.nuevos_guiones(3, usados, CFG)
    assert len(res) == 3
    assert BANCO[0]["titulo"] not in [g["titulo"] for g in res]


def test_limpiar_guion_rechaza_cortos():
    assert ideas.limpiar_guion({"titulo": "a", "segmentos": ["hola"]}) is None


def test_claude_fallo_usa_banco(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    def falla(*a, **k):
        raise RuntimeError("sin red")

    monkeypatch.setattr(ideas, "con_claude", falla)
    assert len(ideas.nuevos_guiones(2, [], CFG)) == 2


def test_huecos_salta_ocupados_y_pasados():
    ahora = datetime(2026, 3, 10, 14, 0).astimezone()
    ocupado = datetime(2026, 3, 10, 20, 0).astimezone()
    h = agenda.huecos([ocupado], ["13:30", "20:00"], ahora, 3)
    assert [(d.day, d.hour, d.minute) for d in h] == [(11, 13, 30), (11, 20, 0), (12, 13, 30)]


def test_huecos_respeta_margen():
    ahora = datetime(2026, 3, 10, 13, 20).astimezone()
    h = agenda.huecos([], ["13:30"], ahora, 1)
    assert h[0].day == 11


def test_cuerpo_programado():
    g = dict(BANCO[0], titulo="T<ítulo>" + "x" * 200)
    cuando = datetime.now().astimezone() + timedelta(days=1)
    b = youtube.cuerpo(g, CFG, cuando)
    assert len(b["snippet"]["title"]) <= 100 and "<" not in b["snippet"]["title"]
    assert b["status"]["privacyStatus"] == "private"
    assert b["status"]["publishAt"].endswith("Z")
    assert "#shorts" in b["snippet"]["description"]
    assert b["status"]["selfDeclaredMadeForKids"] is False


def test_cuerpo_inmediato():
    b = youtube.cuerpo(BANCO[1], CFG, None)
    assert b["status"]["privacyStatus"] == "public" and "publishAt" not in b["status"]


def test_video_corto(carpeta):
    pytest.importorskip("imageio_ffmpeg")
    from shorts_auto import pipeline

    g = {"titulo": "Prueba", "categoria": "Test", "segmentos": ["Uno dos tres.", "Cuatro cinco."],
         "descripcion": "", "etiquetas": [], "fuente": ""}
    cfg = dict(CFG, voz="es-ES-AlvaroNeural", velocidad_voz="+0%", nombre_canal="Canal")
    ruta = pipeline.crear_short(g, carpeta / "v", cfg, sin_voz=True)
    assert ruta.exists() and ruta.stat().st_size > 10_000


class FalsoYouTube:
    def __init__(self):
        self.cuerpos = []

    def videos(self):
        return self

    def insert(self, part, body, media_body, notifySubscribers):
        self.cuerpos.append(body)
        n = len(self.cuerpos)

        class Req:
            def next_chunk(self_inner):
                return None, {"id": f"vid{n}"}

        return Req()


def test_subir_pendientes_programa_y_mueve(carpeta, monkeypatch):
    from shorts_auto import pipeline
    from shorts_auto.config import paths, save_json

    p = paths()
    for i in range(3):
        c = p["cola"] / f"2026010{i}-x"
        c.mkdir()
        save_json(c / "guion.json", dict(BANCO[i]))
        (c / "video.mp4").write_bytes(b"0")
    monkeypatch.setattr("googleapiclient.http.MediaFileUpload", lambda *a, **k: None)
    yt = FalsoYouTube()
    cfg = dict(CFG, videos_por_dia=2, dias_por_adelantado=2, horas_publicacion=["13:30", "20:00"], programar=True)
    assert pipeline.subir_pendientes(cfg, yt=yt) == 2
    assert len(pipeline.en_cola()) == 1
    hist = pipeline.historial()
    assert [h["video_id"] for h in hist] == ["vid1", "vid2"]
    assert hist[0]["publicar_en"] != hist[1]["publicar_en"]
    # Segunda ejecución: queda 1 en cola y el tope (4 por adelantado) lo permite
    assert pipeline.subir_pendientes(cfg, yt=yt) == 1
