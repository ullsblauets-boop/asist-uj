"""Cálculo de las horas de publicación."""

from __future__ import annotations

from datetime import datetime, timedelta


def _hora(texto: str) -> tuple[int, int]:
    h, m = texto.strip().split(":")
    return int(h), int(m)


def huecos(ocupados: list[datetime], horas: list[str], ahora: datetime, n: int,
           margen_min: int = 20, dias: int = 30) -> list[datetime]:
    """Siguientes n horas libres (con zona horaria local), a partir de ahora + margen."""
    tomadas = {o.astimezone().replace(second=0, microsecond=0) for o in ocupados}
    limite = ahora + timedelta(minutes=margen_min)
    res: list[datetime] = []
    dia = ahora.astimezone().date()
    for _ in range(dias):
        for h, m in sorted(_hora(x) for x in horas):
            # naive -> astimezone() aplica las reglas de horario de verano de ese día
            cand = datetime(dia.year, dia.month, dia.day, h, m).astimezone()
            if cand > limite and cand not in tomadas:
                res.append(cand)
                if len(res) == n:
                    return res
        dia += timedelta(days=1)
    return res


def rfc3339_utc(dt: datetime) -> str:
    from datetime import timezone

    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
