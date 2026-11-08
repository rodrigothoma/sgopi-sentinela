"""Caso de uso: sugestão de conexões criminais entre ocorrências (RF06 / UC06 / sq06).

A pontuação mora no domínio (`domain/inquerito/motor_conexoes.py`); aqui ficam a leitura das
candidatas, o enriquecimento opcional pelas áreas de risco e a montagem da saída.
"""
from __future__ import annotations

import logging
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_inqueritos import (
    ConexaoSugeridaOutput,
    InterfaceBuscarConexoesOcorrencia,
)
from application.ports.inbound.interface_inteligencia_areas_risco import InterfaceCalcularAreasRisco
from application.ports.outbound.repositorio_ocorrencia import FiltroOcorrencias, RepositorioOcorrencia
from application.use_cases._comum import obter_ou_falhar
from domain.inquerito.motor_conexoes import AreaRiscoReferencia, MotorConexoes
from domain.ocorrencia.entity import Ocorrencia
from domain.ocorrencia.status import StatusOcorrencia
from domain.shared.exceptions import ValorInvalidoError
from domain.shared.geo import Coordenada
from domain.usuario.permissoes import Permissao

log = logging.getLogger("sgopi.inqueritos.conexoes")

NOME_PADRAO_AREA_RISCO = "Área de Risco"
NIVEL_PADRAO_AREA_RISCO = "ALTA"
SEPARADOR_MOTIVOS = " · "


class BuscarConexoesOcorrencia(InterfaceBuscarConexoesOcorrencia):
    def __init__(
        self,
        repositorio_ocorrencia: RepositorioOcorrencia,
        caso_uso_areas_risco: InterfaceCalcularAreasRisco | None = None,
        motor: MotorConexoes | None = None,
    ) -> None:
        self._repo = repositorio_ocorrencia
        self._areas_risco_uc = caso_uso_areas_risco
        self._motor = motor or MotorConexoes()

    async def executar(self, ator: Ator, ocorrencia_pivo_id: UUID) -> list[ConexaoSugeridaOutput]:
        """Candidatas: ocorrências VALIDADA ainda sem inquérito, ordenadas pela relevância da conexão."""
        ator.exigir(Permissao.CONSULTAR_INQUERITOS)
        pivo = await obter_ou_falhar(
            self._repo.buscar_por_id,
            ocorrencia_pivo_id,
            "Ocorrência de referência não encontrada.",
            chave="ocorrencia.nao_encontrada",
            ocorrencia_id=str(ocorrencia_pivo_id),
        )
        candidatas = await self._repo.listar(
            FiltroOcorrencias(
                status=(StatusOcorrencia.VALIDADA,), limit=self._motor.parametros.limite_candidatas, offset=0
            )
        )
        areas_risco = await self._carregar_areas_risco()
        sugestoes = [
            saida
            for cand in candidatas
            if cand.id != pivo.id and cand.inquerito_id is None
            if (saida := self._sugestao(pivo, cand, areas_risco)) is not None
        ]
        return sorted(sugestoes, key=lambda s: s.pontuacao_relevancia, reverse=True)

    def _sugestao(
        self, pivo: Ocorrencia, cand: Ocorrencia, areas_risco: tuple[AreaRiscoReferencia, ...]
    ) -> ConexaoSugeridaOutput | None:
        resultado = self._motor.avaliar(pivo, cand, areas_risco)
        if not resultado.relevante:
            return None
        return ConexaoSugeridaOutput(
            ocorrencia_id=cand.id,
            numero_protocolo=cand.numero_protocolo,
            natureza=cand.natureza,
            localizacao=cand.localizacao,
            motivo_conexao=SEPARADOR_MOTIVOS.join(resultado.motivos),
            pontuacao_relevancia=resultado.pontuacao,
        )

    async def _carregar_areas_risco(self) -> tuple[AreaRiscoReferencia, ...]:
        """Áreas de risco recentes; são enriquecimento opcional e sua falha não impede a busca."""
        if self._areas_risco_uc is None:
            return ()
        try:
            areas = await self._areas_risco_uc.executar(dias=self._motor.parametros.dias_janela_areas_risco)
        except Exception:
            log.exception("Falha ao calcular áreas de risco; conexões seguem sem esse critério.")
            return ()
        return tuple(_referencia(area) for area in areas)


def _referencia(area: dict) -> AreaRiscoReferencia:
    return AreaRiscoReferencia(
        nome=area.get("nome", NOME_PADRAO_AREA_RISCO),
        nivel=area.get("nivel_risco", NIVEL_PADRAO_AREA_RISCO),
        centro=_centro(area.get("latitude"), area.get("longitude")),
        raio_metros=area.get("raio_metros"),
        protocolos=frozenset(area.get("protocolos") or ()),
    )


def _centro(latitude: object, longitude: object) -> Coordenada | None:
    """Área com centro ausente ou inválido só casa pelos protocolos."""
    if latitude is None or longitude is None:
        return None
    try:
        return Coordenada(float(latitude), float(longitude))  # type: ignore[arg-type]
    except (TypeError, ValueError, ValorInvalidoError):
        return None
