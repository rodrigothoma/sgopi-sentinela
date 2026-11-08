"""Portas de entrada: Alertas de Vencimento de Medida Protetiva (RF09 / UC12)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import UUID

from application.ports.inbound.ator import Ator

MODO_MANUAL = "manual"
MODO_LOTE = "automatico_lote"


@dataclass(frozen=True)
class AlertaVencimentoOutput:
    """`destinatario_email` vazio quando não há e-mail válido cadastrado; a notificação interna sai mesmo assim."""

    medida_id: str
    numero_referencia: str
    dias_restantes: int
    destinatario_email: str
    email_enviado: bool
    notificacao_gerada: bool


@dataclass(frozen=True)
class ResultadoAlertaVencimentoOutput:
    sucesso: bool
    modo: str
    total_processadas: int
    alertas_enviados: int
    detalhes: list[AlertaVencimentoOutput] = field(default_factory=list)


class InterfaceEmitirAlertaVencimentoMedida(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        medida_id: UUID | None = None,
        email_destinatario_customizado: str | None = None,
    ) -> ResultadoAlertaVencimentoOutput:
        """Com `medida_id`, alerta só aquela medida; sem, varre as vigentes que vencem em até 3 dias."""
