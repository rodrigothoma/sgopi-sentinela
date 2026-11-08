"""
Casos de uso privativos do Delegado: ArquivarOcorrencia e ExcluirOcorrencia.

Reaproveitam o pipeline de decisão (papel → transição → auditoria → evento → commit).
A exclusão é lógica: a ocorrência muda para EXCLUIDA e some das listagens sem
filtro explícito, mas permanece consultável para auditoria (RNF03*).
"""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_arquivar_ocorrencia import (
    AutorizacaoDelegadoInput,
    InterfaceArquivarOcorrencia,
    InterfaceExcluirOcorrencia,
)
from application.ports.inbound.interface_consultar_ocorrencias import OcorrenciaDetalheOutput
from application.use_cases.ocorrencia._decisao import DecisaoSobreOcorrencia
from domain.auditoria.catalogo import OperacaoAuditada
from domain.ocorrencia import eventos
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio


class ArquivarOcorrencia(DecisaoSobreOcorrencia, InterfaceArquivarOcorrencia):
    operacao = OperacaoAuditada.OCORRENCIA_ARQUIVAR

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        ocorrencia.arquivar(ator.id, texto_decisao or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_arquivada(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))

    async def executar(self, ator: Ator, input_dto: AutorizacaoDelegadoInput) -> OcorrenciaDetalheOutput:
        return await self._executar_comando(ator, input_dto.ocorrencia_id, input_dto.motivo)


class ExcluirOcorrencia(DecisaoSobreOcorrencia, InterfaceExcluirOcorrencia):
    operacao = OperacaoAuditada.OCORRENCIA_EXCLUIR

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        ocorrencia.excluir(ator.id, texto_decisao or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_excluida(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))

    async def executar(self, ator: Ator, input_dto: AutorizacaoDelegadoInput) -> OcorrenciaDetalheOutput:
        return await self._executar_comando(ator, input_dto.ocorrencia_id, input_dto.motivo)
