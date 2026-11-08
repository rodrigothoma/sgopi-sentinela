"""Formato dos números de documento: PREFIXO-AAAA-NNNNNN, com contador anual por tipo."""
from __future__ import annotations

from enum import Enum

DIGITOS_SEQUENCIAL = 6


class TipoNumeracao(str, Enum):
    """O valor é o prefixo impresso no número do documento."""

    PROTOCOLO = "SGOPI"
    INQUERITO = "IP"
    LAUDO = "LP"
    MEDIDA_PROTETIVA = "MP"
    ORDEM_DESPACHO = "OD"
    OFICIO = "OFI"


def formatar_numero(tipo: TipoNumeracao, ano: int, sequencial: int) -> str:
    return f"{tipo.value}-{ano:04d}-{sequencial:0{DIGITOS_SEQUENCIAL}d}"
