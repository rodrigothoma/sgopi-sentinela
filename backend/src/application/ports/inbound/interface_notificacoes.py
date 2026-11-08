"""Portas de entrada: notificações in-app do usuário (sininho) — RF05, RF09, RF10."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class NotificacaoOutput:
    """`lida`/`lida_em` refletem a leitura do próprio ator quando a notificação é por papel ou departamento."""

    id: UUID
    usuario_id: UUID | None
    papel_destinatario: str | None
    departamento_destinatario: str | None
    titulo: str
    mensagem: str
    tipo: str
    prioridade: str
    link: str | None
    lida: bool
    lida_em: str | None
    criada_em: str


class InterfaceListarNotificacoes(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        apenas_nao_lidas: bool = False,
        limite: int = 50,
        offset: int = 0,
    ) -> tuple[list[NotificacaoOutput], int]:
        """Notificações visíveis ao ator (pessoais, do papel e do departamento) e o total de não lidas."""


class InterfaceMarcarNotificacaoLida(ABC):
    @abstractmethod
    async def executar(self, notificacao_id: UUID, ator: Ator) -> NotificacaoOutput:
        """Registra a leitura só para o ator; notificação de outro destinatário responde 404."""


class InterfaceMarcarTodasNotificacoesLidas(ABC):
    @abstractmethod
    async def executar(self, ator: Ator) -> int:
        """Marca como lidas todas as pendentes do ator e devolve quantas foram marcadas."""
