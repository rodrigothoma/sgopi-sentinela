"""Portas de entrada: Comunicações Interagências (RF10 / UC10)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class EnviarComunicacaoInput:
    departamento_origem: str
    departamentos_destinatarios: list[str]
    assunto: str
    corpo: str
    protocolo_ocorrencia: str | None = None
    nivel_sigilo: str = "PADRAO"
    prioridade: str = "MEDIA"


@dataclass(frozen=True)
class ResponderComunicacaoInput:
    """A resposta herda o sigilo e o protocolo do ofício original e vai ao departamento de origem dele."""

    mensagem_pai_id: UUID
    departamento_origem: str
    assunto: str
    corpo: str
    prioridade: str = "MEDIA"


@dataclass(frozen=True)
class ComunicacaoInteragenciasOutput:
    id: UUID
    numero_oficio: str
    departamento_origem: str
    remetente_id: UUID
    assunto: str
    corpo: str
    nivel_sigilo: str
    prioridade: str
    status_entrega: str
    criada_em: str
    departamentos_destinatarios: list[str] = field(default_factory=list)
    protocolo_ocorrencia: str | None = None
    mensagem_pai_id: UUID | None = None


class InterfaceEnviarComunicacaoInteragencias(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, input_dto: EnviarComunicacaoInput) -> ComunicacaoInteragenciasOutput:
        """Emite um ofício numerado, vinculado ou não a protocolo de ocorrência, e avisa os destinatários."""


class InterfaceConsultarComunicacoesInteragencias(ABC):
    @abstractmethod
    async def executar(
        self,
        ator: Ator,
        departamento: str | None = None,
        protocolo: str | None = None,
    ) -> list[ComunicacaoInteragenciasOutput]:
        """Caixa de entrada/saída: só os ofícios que o ator pode ler pelo sigilo (ou que ele enviou)."""


class InterfaceResponderComunicacaoInteragencias(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, input_dto: ResponderComunicacaoInput) -> ComunicacaoInteragenciasOutput:
        """Responde a um ofício visível ao ator, na mesma thread."""
