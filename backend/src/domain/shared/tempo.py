"""
Fuso operacional (puro Python: ``zoneinfo`` é stdlib).

Instantes trafegam em UTC (``Relogio``); datas de calendário — vencimento de medida, "hoje" —
são as do fuso da operação. ``agora.date()`` em UTC erra o dia entre 21h e 24h em Brasília.
"""
from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

FUSO_OPERACIONAL = ZoneInfo("America/Sao_Paulo")


def para_utc(instante: datetime) -> datetime:
    """Instante em UTC; um instante sem fuso (legado ou SQLite) é tratado como já estando em UTC."""
    if instante.tzinfo is None:
        return instante.replace(tzinfo=UTC)
    return instante.astimezone(UTC)


def data_operacional(instante: datetime) -> date:
    """Data de calendário do instante no fuso da operação (instante naive é tratado como UTC)."""
    return para_utc(instante).astimezone(FUSO_OPERACIONAL).date()


def inicio_do_dia_operacional(dia: date) -> datetime:
    """Meia-noite do ``dia`` no fuso da operação (aware): limite de períodos por data de calendário."""
    return datetime(dia.year, dia.month, dia.day, tzinfo=FUSO_OPERACIONAL)
