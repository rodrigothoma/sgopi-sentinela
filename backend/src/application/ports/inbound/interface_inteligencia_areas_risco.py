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


class InterfaceEmitirAlertaCriticidade(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, dados_alerta: dict) -> dict:
        """Emite formalmente um alerta de criticidade (UC11 / sq11) com gravação de auditoria."""


class InterfaceConfirmarCienciaAlerta(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, alerta_id: str) -> None:
        """Registra no log de auditoria a ciência expressa do Supervisor (UC11)."""
