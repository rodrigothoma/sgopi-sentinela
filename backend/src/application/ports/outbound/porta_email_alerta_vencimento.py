"""Porta de saída: e-mail oficial à vítima sobre o vencimento da medida protetiva (RF09 / UC12)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class DadosAlertaVencimento:
    numero_referencia: str
    nome_vitima: str
    nome_agressor: str
    data_vencimento: date
    dias_restantes: int
    tipos_restricao: list[str] = field(default_factory=list)


class PortaEmailAlertaVencimento(ABC):
    @abstractmethod
    async def enviar_alerta(self, para: str, dados: DadosAlertaVencimento) -> bool:
        """Compõe e envia o e-mail; devolve False (sem lançar) quando o envio falha, para o alerta seguir."""
