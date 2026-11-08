"""Portas de entrada: Inteligência Criminal, Áreas de Risco e Alertas de Criticidade (RF05 / UC05 / UC11)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from application.ports.inbound.ator import Ator


@dataclass
class AreaRiscoOutput:
    """Mancha criminal pronta para o mapa tático e para o motor de conexões."""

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


class InterfaceCalcularAreasRisco(ABC):
    @abstractmethod
    async def executar(self, dias: int = 7) -> list[AreaRiscoOutput]:
        """Áreas de risco das ocorrências georreferenciadas dos últimos `dias`, mais ativas primeiro."""


@dataclass(frozen=True)
class AlertaCriticidadeInput:
    """Alerta tático sobre uma mancha; os campos vão inteiros para os metadados da notificação e a auditoria."""

    titulo: str
    mensagem: str
    nivel_criticidade: str
    area_risco_id: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    raio_metros: float | None = None
    papel_destinatario: str | None = None


@dataclass(frozen=True)
class AlertaCriticidadeOutput:
    alerta_id: str
    titulo: str
    status: str
    criada_em: str


class InterfaceEmitirAlertaCriticidade(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, input_dto: AlertaCriticidadeInput) -> AlertaCriticidadeOutput:
        """Emite o alerta (UC11 / sq11): notificação ao papel de destino, auditoria e difusão em tempo real."""


class InterfaceConfirmarCienciaAlerta(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, alerta_id: str) -> None:
        """Registra a ciência expressa do Supervisor (UC11); id inválido ou inexistente responde 404."""
