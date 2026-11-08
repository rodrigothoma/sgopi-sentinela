"""Caso de uso das manchas criminais / áreas de risco (RF05 / UC05); os alertas estão em `alertas_criticidade.py`."""
from __future__ import annotations

from datetime import timedelta

from application.ports.inbound.interface_inteligencia_areas_risco import (
    AreaRiscoOutput,
    InterfaceCalcularAreasRisco,
)
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_ocorrencia import FiltroOcorrencias, RepositorioOcorrencia
from domain.inteligencia.manchas import (
    PARAMETROS_AREAS_RISCO_PADRAO,
    AreaRisco,
    ParametrosAreasRisco,
    PontoOcorrencia,
    identificar_areas_risco,
)


class CalcularAreasRisco(InterfaceCalcularAreasRisco):
    """Lê as ocorrências recentes e delega o agrupamento ao serviço de manchas do domínio."""

    def __init__(
        self,
        repositorio_ocorrencia: RepositorioOcorrencia,
        relogio: Relogio,
        parametros: ParametrosAreasRisco = PARAMETROS_AREAS_RISCO_PADRAO,
    ) -> None:
        self._repo_ocorrencia = repositorio_ocorrencia
        self._relogio = relogio
        self._parametros = parametros

    async def executar(self, dias: int = 7) -> list[AreaRiscoOutput]:
        agora = self._relogio.agora()
        inicio_periodo = agora - timedelta(days=dias)
        recentes = await self._repo_ocorrencia.listar(
            FiltroOcorrencias(limit=self._parametros.limite_varredura, mais_recentes_primeiro=True)
        )
        pontos = [
            PontoOcorrencia(o.numero_protocolo, o.natureza, o.coordenada, o.criada_em)
            for o in recentes
            if o.coordenada is not None and o.criada_em >= inicio_periodo
        ]
        areas = [_para_output(area) for area in identificar_areas_risco(pontos, agora, self._parametros)]
        return sorted(areas, key=lambda a: (a.total_24h, a.total_ocorrencias), reverse=True)


def _para_output(area: AreaRisco) -> AreaRiscoOutput:
    return AreaRiscoOutput(
        id=f"area-risco-{area.grupo}",
        nome=f"Zona Crítica {area.grupo} — {', '.join(area.naturezas_predominantes)}",
        latitude=round(area.centro.latitude, 6),
        longitude=round(area.centro.longitude, 6),
        raio_metros=round(area.raio_metros, 1),
        nivel_risco=area.nivel.value,
        total_ocorrencias=area.total_ocorrencias,
        total_24h=area.total_janela_curta,
        naturezas_predominantes=list(area.naturezas_predominantes),
        protocolos=list(area.protocolos),
    )
