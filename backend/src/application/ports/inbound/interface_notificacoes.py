"""Portas de entrada: Gestão de Notificações e Alertas (RF05, RF09, RF10)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class NotificacaoOutput:
    """Notificação vista pelo destinatário; instantes em ISO 8601."""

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


@dataclass(frozen=True)
class ListaNotificacoesOutput:
    """Página de notificações e o total de não lidas do ator (independe da página)."""

    itens: list[NotificacaoOutput]
    nao_lidas: int


class InterfaceListarNotificacoes(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        apenas_nao_lidas: bool = False,
        limite: int = 50,
        offset: int = 0,
    ) -> ListaNotificacoesOutput:
        """Retorna lista de notificações do usuário/papel e o total de não lidas."""


class InterfaceMarcarNotificacaoLida(ABC):
    @abstractmethod
    async def executar(self, notificacao_id: UUID, ator: Ator) -> NotificacaoOutput:
        """Marca uma notificação individual como lida."""


class InterfaceMarcarTodasNotificacoesLidas(ABC):
    @abstractmethod
    async def executar(self, ator: Ator) -> int:
        """Marca todas as notificações pendentes do usuário como lidas."""


class InterfaceCriarNotificacao(ABC):
    @abstractmethod
    async def executar(
        self,
        *,
        titulo: str,
        mensagem: str,
        tipo: str = "SISTEMA",
        prioridade: str = "MEDIA",
        usuario_id: UUID | None = None,
        papel_destinatario: str | None = None,
        departamento_destinatario: str | None = None,
        link: str | None = None,
        metadados: dict | None = None,
    ) -> NotificacaoOutput:
        """Cria e distribui uma notificação via persistência e barramento de eventos."""



