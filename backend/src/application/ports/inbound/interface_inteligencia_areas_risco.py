"""Portas de entrada: Inteligência Criminal, Áreas de Risco e Alertas de Criticidade (RF05 / UC05 / UC11)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from application.ports.inbound.ator import Ator
from domain.notificacao.entity import NivelCriticidadeAlerta


@dataclass(frozen=True)
class AreaRiscoOutput:
    """Mancha criminal: agrupamento de ocorrências próximas com centro, raio e naturezas mais frequentes."""

    id: str
    nome: str
    latitude: float
    longitude: float
    raio_metros: float
    nivel_risco: str
    total_ocorrencias: int
    total_24h: int
    naturezas_predominantes: list[str]
    protocolos: list[str]


@dataclass(frozen=True)
class AlertaCriticidadeInput:
    """Alerta tático (UC11); vai inteiro para os metadados da notificação, a auditoria e o WebSocket."""

    titulo: str
    mensagem: str
    area_risco_id: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    raio_metros: float | None = None
    nivel_criticidade: str = NivelCriticidadeAlerta.CRITICA.value
    papel_destinatario: str | None = None


@dataclass(frozen=True)
class AlertaCriticidadeOutput:
    alerta_id: UUID
    titulo: str
    status: str
    criada_em: str


class InterfaceCalcularAreasRisco(ABC):
    @abstractmethod
    async def executar(self, dias: int = 7) -> list[AreaRiscoOutput]:
        """Calcula clusters e áreas de risco com base nas ocorrências georreferenciadas."""


class InterfaceEmitirAlertaCriticidade(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, dados_alerta: AlertaCriticidadeInput) -> AlertaCriticidadeOutput:
        """Emite formalmente um alerta de criticidade (UC11 / sq11) com gravação de auditoria."""


class InterfaceConfirmarCienciaAlerta(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, alerta_id: str) -> None:
        """Registra no log de auditoria a ciência expressa do Supervisor (UC11)."""
