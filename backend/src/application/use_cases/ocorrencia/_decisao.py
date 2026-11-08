"""Base das decisões do Delegado sobre uma ocorrência (RF04*): validar, devolver, rejeitar, arquivar e excluir.

Cada decisão transiciona o status, audita status e versão antes e depois com o texto da decisão,
notifica o agente autor na mesma transação (quando a decisão define o aviso) e, após o commit,
publica o evento da ocorrência e o da notificação. Decisão dupla é barrada pelo controle otimista (RNF03).
"""
from __future__ import annotations

from abc import abstractmethod
from datetime import datetime
from typing import ClassVar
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
from application.use_cases._comum import carregar_ocorrencia
from application.use_cases.ocorrencia._mapeadores import para_detalhe
from domain.auditoria.catalogo import EntidadeAuditada
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.notificacao.eventos import notificacao_emitida
from domain.ocorrencia.entity import Ocorrencia, OrigemOcorrencia
from domain.shared.eventos import EventoDominio
from domain.usuario.entity import Papel

ROTA_MINHAS_OCORRENCIAS = "/minhas"


class DecisaoSobreOcorrencia(ComandoAuditado[Ocorrencia, str | None, OcorrenciaDetalheOutput]):
    """A entrada é o texto da decisão (despacho, justificativa ou motivo), gravado no histórico."""

    entidade_auditada = EntidadeAuditada.OCORRENCIA
    campo_texto_auditoria: ClassVar[str] = "justificativa"
    papeis: ClassVar[tuple[Papel, ...]] = (Papel.DELEGADO,)
    # Decisões que avisam o agente autor definem o título (com {protocolo}) e a prioridade
    titulo_notificacao: ClassVar[str | None] = None
    prioridade_notificacao: ClassVar[PrioridadeNotificacao] = PrioridadeNotificacao.MEDIA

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
    def _decidir(self, ocorrencia: Ocorrencia, ator: Ator, texto_decisao: str | None, agora: datetime) -> None:
        """Chama a transição do domínio correspondente à decisão."""

    @abstractmethod
    def _evento(self, ocorrencia: Ocorrencia, agora: datetime) -> EventoDominio: ...

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir_papel(*self.papeis)

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> Ocorrencia:
        return await carregar_ocorrencia(self._repositorio, entidade_id)

    def _estado_antes(self, entidade: Ocorrencia) -> dict[str, object]:
        return {"status": entidade.status.value, "versao": entidade.versao}

    async def _aplicar(self, entidade: Ocorrencia, ator: Ator, entrada: str | None, agora: datetime) -> None:
        self._decidir(entidade, ator, entrada, agora)

    async def _salvar(self, entidade: Ocorrencia) -> None:
        await self._repositorio.salvar(entidade)

    def _estado_depois(self, entidade: Ocorrencia, entrada: str | None) -> dict[str, object]:
        return {
            "status": entidade.status.value,
            "versao": entidade.versao,
            self.campo_texto_auditoria: entidade.historico_status[-1].justificativa,
        }

    async def _efeitos_na_transacao(self, entidade: Ocorrencia, ator: Ator, agora: datetime) -> list[EventoDominio]:
        notificacao = self._notificacao_ao_autor(entidade, agora)
        if notificacao is None or self._notificacoes is None:
            return []
        await self._notificacoes.salvar(notificacao)
        return [notificacao_emitida(notificacao)]

    def _eventos(self, entidade: Ocorrencia, agora: datetime) -> list[EventoDominio]:
        return [self._evento(entidade, agora)]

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
