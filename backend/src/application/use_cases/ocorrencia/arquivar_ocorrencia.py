"""
Casos de uso privativos do Delegado: ArquivarOcorrencia e ExcluirOcorrencia, sobre a ``DecisaoBase``.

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
from application.use_cases.ocorrencia._decisao import DecisaoBase
from domain.ocorrencia import eventos
from domain.ocorrencia.auditoria import OcorrenciaArquivada, OcorrenciaExcluida
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio


class ArquivarOcorrencia(DecisaoBase[AutorizacaoDelegadoInput], InterfaceArquivarOcorrencia):
    evento_auditoria = OcorrenciaArquivada

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: AutorizacaoDelegadoInput, agora: datetime) -> None:
        ocorrencia.arquivar(ator.id, dados.motivo or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_arquivada(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))


class ExcluirOcorrencia(DecisaoBase[AutorizacaoDelegadoInput], InterfaceExcluirOcorrencia):
    evento_auditoria = OcorrenciaExcluida

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: AutorizacaoDelegadoInput, agora: datetime) -> None:
        ocorrencia.excluir(ator.id, dados.motivo or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_excluida(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))
