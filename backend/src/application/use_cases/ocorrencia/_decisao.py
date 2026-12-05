"""DecisaoBase: decisões do Delegado sobre uma ocorrência (revisão, arquivamento e exclusão lógica).

Cada decisão segue o ``ComandoAuditado``: papel → transição → salvar → auditoria → aviso ao
agente autor (na mesma transação) → commit → eventos. Decisão dupla é barrada pelo controle
otimista de versão ao salvar (RNF03).
"""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_consultar_ocorrencias import OcorrenciaDetalheOutput
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases.ocorrencia._comum import carregar_ocorrencia
from application.use_cases.ocorrencia._mapeadores import para_detalhe
from domain.auditoria.evento import EventoAuditoria
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.notificacao.eventos import notificacao_emitida
from domain.ocorrencia.auditoria import DecisaoSobreOcorrencia, SituacaoOcorrencia
from domain.ocorrencia.entity import Ocorrencia, OrigemOcorrencia
from domain.shared.eventos import EventoDominio
from domain.usuario.entity import Papel

ROTA_MINHAS_OCORRENCIAS = "/minhas"


class _PedidoDecisao(Protocol):
    ocorrencia_id: UUID


class DecisaoBase[D: _PedidoDecisao](ComandoAuditado[Ocorrencia, D, OcorrenciaDetalheOutput]):
    # Evento de auditoria da decisão (define o nome da operação e o campo do texto).
    evento_auditoria: type[DecisaoSobreOcorrencia]
    papeis: tuple[Papel, ...] = (Papel.DELEGADO,)
    # Decisões que avisam o agente autor definem o título (com {protocolo}) e a prioridade
    titulo_notificacao: str | None = None
    prioridade_notificacao: PrioridadeNotificacao = PrioridadeNotificacao.MEDIA

    def __init__(
        self,
        repositorio: RepositorioOcorrencia,
        uow: UnidadeDeTrabalho,
        relogio: Relogio,
        auditoria: PortaAuditoria,
        publicador: PublicadorEventos,
        notificacoes: RepositorioNotificacao | None = None,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria, publicador=publicador)
        self._repositorio = repositorio
        self._notificacoes = notificacoes

    @abstractmethod
    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, dados: D, agora: datetime) -> None:
        """Aplica a transição de status da decisão na ocorrência."""

    @abstractmethod
    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio:
        """Evento de domínio publicado após o commit."""

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir_papel(*self.papeis)

    async def _carregar(self, ator: Ator, dados: D) -> Ocorrencia:
        return await carregar_ocorrencia(self._repositorio, dados.ocorrencia_id)

    async def _aplicar(self, entidade: Ocorrencia, ator: Ator, dados: D, agora: datetime) -> EventoAuditoria:
        antes = SituacaoOcorrencia.de(entidade)
        self._decidir(entidade, ator, dados, agora)
        return self.evento_auditoria.de(entidade, antes)

    async def _salvar(self, entidade: Ocorrencia) -> None:
        await self._repositorio.salvar(entidade)

    async def _efeitos_na_transacao(self, entidade: Ocorrencia, agora: datetime) -> Sequence[EventoDominio]:
        evento = self._evento(entidade, agora)
        notificacao = self._notificacao_ao_autor(entidade, agora)
        if notificacao is None or self._notificacoes is None:
            return (evento,)
        await self._notificacoes.salvar(notificacao)
        return (evento, notificacao_emitida(notificacao))

    async def _saida(self, entidade: Ocorrencia, ator: Ator, agora: datetime) -> OcorrenciaDetalheOutput:
        return para_detalhe(entidade, ator)

    def _notificacao_ao_autor(self, ocorrencia: Ocorrencia, agora: datetime) -> Notificacao | None:
        """Aviso pessoal ao agente que lavrou a ocorrência (RF04). Comunicação do cidadão
        (origem PUBLICA) não tem agente autor a avisar — o "autor" é o usuário de sistema."""
        if self._notificacoes is None or self.titulo_notificacao is None:
            return None
        if ocorrencia.origem == OrigemOcorrencia.PUBLICA:
            return None
        protocolo = ocorrencia.numero_protocolo
        texto_decisao = ocorrencia.historico_status[-1].justificativa
        mensagem = f"{ocorrencia.natureza} — {texto_decisao}" if texto_decisao else ocorrencia.natureza
        return Notificacao.criar(
            titulo=self.titulo_notificacao.format(protocolo=protocolo),
            mensagem=mensagem,
            tipo=TipoNotificacao.REVISAO_OCORRENCIA,
            prioridade=self.prioridade_notificacao,
            usuario_id=ocorrencia.agente_policial_id,
            link=f"{ROTA_MINHAS_OCORRENCIAS}?protocolo={protocolo}&ocorrencia={ocorrencia.id}",
            metadados={
                "ocorrencia_id": str(ocorrencia.id),
                "numero_protocolo": protocolo,
                "status": ocorrencia.status.value,
            },
            instante=agora,
        )
