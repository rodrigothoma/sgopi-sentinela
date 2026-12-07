"""Template Method dos comandos auditados (RNF03): alteração de agregado existente e criação de agregado novo.

As duas variantes compartilham um único esqueleto transacional (``_EsqueletoComandoAuditado``) e
diferem só no passo que produz o agregado: ``ComandoAuditado`` carrega e aplica a mudança,
``ComandoCriacaoAuditado`` cria. O resto da sequência é fixo e não pode ser reordenado pelas
subclasses.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from domain.auditoria.evento import EventoAuditoria
from domain.shared.eventos import EventoDominio

log = logging.getLogger("sgopi.comandos")


class _EsqueletoComandoAuditado[E, D, S](ABC):
    """autorizar → [produzir → salvar → auditar → efeitos → commit] → publicar → saída.

    ``E`` é o agregado (ou um agrupamento de agregados lidos juntos), ``D`` o DTO de entrada e
    ``S`` a saída. Tudo entre colchetes roda numa só transação: a auditoria é gravada no mesmo
    commit da mudança e qualquer falha (inclusive o conflito de versão ao salvar) desfaz o
    conjunto. Eventos de domínio só são publicados depois do commit, para nenhum assinante
    reagir a uma mudança desfeita.

    Efeitos fora do banco (disco, e-mail) não voltam com o rollback: quando o passo que produz
    o agregado faz um deles, a subclasse o desfaz em ``_compensar``, chamado se a transação
    falhar depois desse passo.
    """

    def __init__(
        self,
        *,
        uow: UnidadeDeTrabalho,
        relogio: Relogio,
        auditoria: PortaAuditoria,
        publicador: PublicadorEventos | None = None,
    ) -> None:
        self._uow = uow
        self._relogio = relogio
        self._auditoria = auditoria
        self._publicador = publicador

    async def executar(self, ator: Ator, dados: D) -> S:
        self._autorizar(ator)
        agora = self._relogio.agora()
        async with self._uow:
            entidade, evento_auditoria = await self._produzir(ator, dados, agora)
            try:
                eventos = await self._persistir(entidade, evento_auditoria, ator, agora)
            except Exception:
                await self._compensar_sem_mascarar(entidade)
                raise
        await self._publicar(eventos)
        return await self._saida(entidade, ator, agora)

    async def _persistir(
        self, entidade: E, evento_auditoria: EventoAuditoria, ator: Ator, agora: datetime
    ) -> Sequence[EventoDominio]:
        await self._salvar(entidade)
        await self._auditoria.registrar(evento_auditoria, ator.contexto_auditoria(agora))
        eventos = await self._efeitos_na_transacao(entidade, agora)
        await self._uow.commit()
        return eventos

    @abstractmethod
    async def _produzir(self, ator: Ator, dados: D, agora: datetime) -> tuple[E, EventoAuditoria]:
        """Passo que distingue as variantes: devolve o agregado pronto e o evento de auditoria."""

    @abstractmethod
    def _autorizar(self, ator: Ator) -> None:
        """Lança ``AcessoNegadoError`` antes de qualquer leitura ou escrita."""

    @abstractmethod
    async def _salvar(self, entidade: E) -> None: ...

    @abstractmethod
    async def _saida(self, entidade: E, ator: Ator, agora: datetime) -> S: ...

    async def _efeitos_na_transacao(self, entidade: E, agora: datetime) -> Sequence[EventoDominio]:
        """Gravações extras no mesmo commit (ex.: notificação); devolve os eventos a publicar depois dele."""
        return ()

    async def _compensar(self, entidade: E) -> None:
        """Desfaz efeitos externos do passo de produção quando a transação falha depois dele.

        Padrão: nada a desfazer (o rollback do banco basta).
        """
        return None

    async def _compensar_sem_mascarar(self, entidade: E) -> None:
        """A falha original é a que sobe: erro na compensação só é registrado em log."""
        try:
            await self._compensar(entidade)
        except Exception:
            log.exception("%s: falha ao compensar efeito externo após erro na transação", type(self).__name__)

    async def _publicar(self, eventos: Sequence[EventoDominio]) -> None:
        if not eventos:
            return
        if self._publicador is None:
            raise RuntimeError(f"{type(self).__name__} gerou eventos de domínio, mas foi montado sem publicador.")
        for evento in eventos:
            await self._publicador.publicar(evento)


class ComandoAuditado[E, D, S](_EsqueletoComandoAuditado[E, D, S]):
    """Alteração de agregado existente: produzir = carregar → aplicar.

    ``_carregar`` também é o lugar das pré-condições que dependem de outros agregados (ex.: a
    ordem de despacho ativa de uma viatura): elas são verificadas antes de qualquer mutação.
    """

    async def _produzir(self, ator: Ator, dados: D, agora: datetime) -> tuple[E, EventoAuditoria]:
        entidade = await self._carregar(ator, dados)
        return entidade, await self._aplicar(entidade, ator, dados, agora)

    @abstractmethod
    async def _carregar(self, ator: Ator, dados: D) -> E:
        """Carrega o agregado alvo (ou lança ``EntidadeNaoEncontradaError``)."""

    @abstractmethod
    async def _aplicar(self, entidade: E, ator: Ator, dados: D, agora: datetime) -> EventoAuditoria:
        """Aplica a mudança de domínio e devolve o evento de auditoria (com o estado anterior, se houver)."""


class ComandoCriacaoAuditado[E, D, S](_EsqueletoComandoAuditado[E, D, S]):
    """Criação de agregado novo: produzir = criar.

    ``_criar`` valida referências, obtém o número sequencial e chama a fábrica do domínio dentro
    da transação, para que o número e o agregado sejam confirmados (ou desfeitos) juntos.
    """

    async def _produzir(self, ator: Ator, dados: D, agora: datetime) -> tuple[E, EventoAuditoria]:
        return await self._criar(ator, dados, agora)

    @abstractmethod
    async def _criar(self, ator: Ator, dados: D, agora: datetime) -> tuple[E, EventoAuditoria]:
        """Cria o agregado pela fábrica do domínio e devolve-o com o evento de auditoria da criação."""
