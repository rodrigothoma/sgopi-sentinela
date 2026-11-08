"""
Casos de uso de revisão pelo Delegado (RF04*): ValidarOcorrencia, DevolverParaCorrecao,
RejeitarOcorrencia. Cada decisão: verifica papel, transiciona, audita, notifica o agente
autor (na mesma transação), confirma e publica os eventos. Decisão dupla é bloqueada pelo
optimistic locking (RNF03).
"""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_consultar_ocorrencias import OcorrenciaDetalheOutput
from application.ports.inbound.interface_revisar_ocorrencia import (
    DecisaoRevisaoInput,
    InterfaceDevolverParaCorrecao,
    InterfaceRejeitarOcorrencia,
    InterfaceValidarOcorrencia,
    ValidarOcorrenciaInput,
)
from application.use_cases.ocorrencia._decisao import DecisaoSobreOcorrencia
from domain.auditoria.catalogo import OperacaoAuditada
from domain.notificacao.entity import PrioridadeNotificacao
from domain.ocorrencia import eventos
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio


class ValidarOcorrencia(DecisaoSobreOcorrencia, InterfaceValidarOcorrencia):
    operacao = OperacaoAuditada.OCORRENCIA_VALIDAR
    campo_texto_auditoria = "despacho"
    titulo_notificacao = "Ocorrência {protocolo} validada pelo Delegado"
    prioridade_notificacao = PrioridadeNotificacao.BAIXA

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        ocorrencia.validar(ator.id, agora, texto_decisao)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_validada(
            ocorrencia.id, agora, numero_protocolo=ocorrencia.numero_protocolo, natureza=ocorrencia.natureza,
            latitude=ocorrencia.coordenada.latitude, longitude=ocorrencia.coordenada.longitude,
        )

    async def executar(self, ator: Ator, input_dto: ValidarOcorrenciaInput) -> OcorrenciaDetalheOutput:
        return await self._executar_comando(ator, input_dto.ocorrencia_id, input_dto.despacho)


class DevolverParaCorrecao(DecisaoSobreOcorrencia, InterfaceDevolverParaCorrecao):
    operacao = OperacaoAuditada.OCORRENCIA_DEVOLVER_PARA_CORRECAO
    titulo_notificacao = "Ocorrência {protocolo} devolvida para correção"
    prioridade_notificacao = PrioridadeNotificacao.ALTA

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        ocorrencia.devolver_para_correcao(ator.id, texto_decisao or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_devolvida(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))

    async def executar(self, ator: Ator, input_dto: DecisaoRevisaoInput) -> OcorrenciaDetalheOutput:
        return await self._executar_comando(ator, input_dto.ocorrencia_id, input_dto.justificativa)


class RejeitarOcorrencia(DecisaoSobreOcorrencia, InterfaceRejeitarOcorrencia):
    operacao = OperacaoAuditada.OCORRENCIA_REJEITAR
    titulo_notificacao = "Ocorrência {protocolo} rejeitada pelo Delegado"

    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        ocorrencia.rejeitar(ator.id, texto_decisao or "", agora)

    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        return eventos.ocorrencia_rejeitada(ocorrencia.id, agora, agente_policial_id=str(ocorrencia.agente_policial_id))

    async def executar(self, ator: Ator, input_dto: DecisaoRevisaoInput) -> OcorrenciaDetalheOutput:
        return await self._executar_comando(ator, input_dto.ocorrencia_id, input_dto.justificativa)
