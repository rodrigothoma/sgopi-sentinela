"""Portas de entrada: Comunicações Interagências (RF10 / UC10)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class ComunicacaoInteragenciasOutput:
    """Ofício interagências; ``mensagem_pai_id`` liga a resposta ao ofício original (thread)."""

    id: UUID
    numero_oficio: str
    departamento_origem: str
    departamentos_destinatarios: list[str]
    remetente_id: UUID
    assunto: str
    corpo: str
    protocolo_ocorrencia: str | None
    nivel_sigilo: str
    prioridade: str
    status_entrega: str
    mensagem_pai_id: UUID | None
    criada_em: str


class InterfaceEnviarComunicacaoInteragencias(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        departamento_origem: str,
        departamentos_destinatarios: list[str],
        assunto: str,
        corpo: str,
        protocolo_ocorrencia: str | None = None,
        nivel_sigilo: str = "PADRAO",
        prioridade: str = "MEDIA",
    ) -> ComunicacaoInteragenciasOutput:
        """Emite formalmente um ofício interagências vinculado ou não a protocolo de ocorrência."""


class InterfaceConsultarComunicacoesInteragencias(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        departamento: str | None = None,
        protocolo: str | None = None,
    ) -> list[ComunicacaoInteragenciasOutput]:
        """Consulta comunicações interagências na caixa de entrada/saída."""


class InterfaceResponderComunicacaoInteragencias(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        mensagem_pai_id: UUID,
        departamento_origem: str,
        assunto: str,
        corpo: str,
        prioridade: str = "MEDIA",
    ) -> ComunicacaoInteragenciasOutput:
        """Responde formalmente a uma comunicação anterior (thread)."""
