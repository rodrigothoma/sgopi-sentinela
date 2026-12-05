"""
Casos de uso de revisão pelo Delegado (RF04*): ValidarOcorrencia, DevolverParaCorrecao e
RejeitarOcorrencia, sobre a ``DecisaoBase`` (auditoria e aviso ao agente autor na mesma transação).
"""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_revisar_ocorrencia import (
    DecisaoRevisaoInput,
    InterfaceDevolverParaCorrecao,
    InterfaceRejeitarOcorrencia,
    InterfaceValidarOcorrencia,
    ValidarOcorrenciaInput,
)
from application.use_cases.ocorrencia._decisao import DecisaoBase
from domain.notificacao.entity import PrioridadeNotificacao
from domain.ocorrencia import eventos
from domain.ocorrencia.auditoria import OcorrenciaDevolvidaParaCorrecao, OcorrenciaRejeitada, OcorrenciaValidada
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio


class ValidarOcorrencia(DecisaoBase[ValidarOcorrenciaInput], InterfaceValidarOcorrencia):
    evento_auditoria = OcorrenciaValidada
    titulo_notificacao = "Ocorrência {protocolo} validada pelo Delegado"
    prioridade_notificacao = PrioridadeNotificacao.BAIXA

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: ValidarOcorrenciaInput, agora: datetime) -> None:
        ocorrencia.validar(ator.id, agora, dados.despacho)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_validada(
            ocorrencia.id, agora, numero_protocolo=ocorrencia.numero_protocolo, natureza=ocorrencia.natureza,
            latitude=ocorrencia.coordenada.latitude, longitude=ocorrencia.coordenada.longitude,
            agente_policial_id=str(ocorrencia.agente_policial_id),
        )


class DevolverParaCorrecao(DecisaoBase[DecisaoRevisaoInput], InterfaceDevolverParaCorrecao):
    evento_auditoria = OcorrenciaDevolvidaParaCorrecao
    titulo_notificacao = "Ocorrência {protocolo} devolvida para correção"
    prioridade_notificacao = PrioridadeNotificacao.ALTA

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: DecisaoRevisaoInput, agora: datetime) -> None:
        ocorrencia.devolver_para_correcao(ator.id, dados.justificativa or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_devolvida(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))


class RejeitarOcorrencia(DecisaoBase[DecisaoRevisaoInput], InterfaceRejeitarOcorrencia):
    evento_auditoria = OcorrenciaRejeitada
    titulo_notificacao = "Ocorrência {protocolo} rejeitada pelo Delegado"

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: DecisaoRevisaoInput, agora: datetime) -> None:
        ocorrencia.rejeitar(ator.id, dados.justificativa or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_rejeitada(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))
