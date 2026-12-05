"""Portas de entrada: Alertas de Vencimento de Medida Protetiva (RF09 / UC12)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class DetalheAlertaVencimentoOutput:
    """Alerta de uma medida; ``destinatario_email`` vazio quando não há contato cadastrado."""

    medida_id: UUID
    numero_referencia: str
    dias_restantes: int
    destinatario_email: str
    email_enviado: bool
    notificacao_gerada: bool


@dataclass(frozen=True)
class ResultadoAlertaVencimentoOutput:
    """``modo`` é ``manual`` (uma medida) ou ``automatico_lote`` (varredura das vigentes)."""

    modo: str
    total_processadas: int
    alertas_enviados: int
    detalhes: list[DetalheAlertaVencimentoOutput]
    sucesso: bool = True


class InterfaceEmitirAlertaVencimentoMedida(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        medida_id: UUID | None = None,
        email_destinatario_customizado: str | None = None,
    ) -> ResultadoAlertaVencimentoOutput:
        """Dispara alerta de vencimento de medida (manual por medida_id ou automático em lote)."""
