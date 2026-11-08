"""Porta de saída: numeração sequencial anual dos documentos (protocolo, inquérito, laudo, medida, ordem, ofício).

O caso de uso diz qual numeração quer pelo `TipoNumeracao` (formato em `domain/shared/numeracao.py`),
então uma única implementação atende a todos, com um contador independente por tipo e por ano.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from domain.shared.numeracao import TipoNumeracao


class GeradorNumeroSequencial(ABC):
    @abstractmethod
    async def proximo(self, tipo: TipoNumeracao, ano: int) -> str:
        """Reserva o próximo número do tipo no ano; precisa ser atômico sob concorrência (RF01* critério 3)."""
