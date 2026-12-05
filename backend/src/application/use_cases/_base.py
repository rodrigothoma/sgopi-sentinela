"""ComandoAuditado: esqueleto dos casos de uso que alteram um agregado existente com auditoria (RNF03)."""
from __future__ import annotations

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


class ComandoAuditado[E, D, S](ABC):
    """Template Method: autorizar → [carregar → aplicar → salvar → auditar → efeitos → commit] → publicar → saída.

    ``E`` é o agregado, ``D`` o DTO de entrada e ``S`` a saída. Tudo entre colchetes roda numa só
    transação: a auditoria é gravada no mesmo commit da mudança e qualquer falha (inclusive o
    conflito de versão ao salvar) desfaz o conjunto. Eventos de domínio só são publicados depois
    do commit, para nenhum assinante reagir a uma mudança desfeita.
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
            entidade = await self._carregar(ator, dados)
            evento_auditoria = await self._aplicar(entidade, ator, dados, agora)
            await self._salvar(entidade)
            await self._auditoria.registrar(evento_auditoria, ator.contexto_auditoria(agora))
            eventos = await self._efeitos_na_transacao(entidade, agora)
            await self._uow.commit()
        await self._publicar(eventos)
        return await self._saida(entidade, ator, agora)

    @abstractmethod
    def _autorizar(self, ator: Ator) -> None:
        """Lança ``AcessoNegadoError`` antes de qualquer leitura ou escrita."""

    @abstractmethod
    async def _carregar(self, ator: Ator, dados: D) -> E:
        """Carrega o agregado alvo (ou lança ``EntidadeNaoEncontradaError``)."""

    @abstractmethod
    async def _aplicar(self, entidade: E, ator: Ator, dados: D, agora: datetime) -> EventoAuditoria:
        """Aplica a mudança de domínio e devolve o evento de auditoria (com o estado anterior, se houver)."""

    @abstractmethod
    async def _salvar(self, entidade: E) -> None: ...

    @abstractmethod
    async def _saida(self, entidade: E, ator: Ator, agora: datetime) -> S: ...

    async def _efeitos_na_transacao(self, entidade: E, agora: datetime) -> Sequence[EventoDominio]:
        """Gravações extras no mesmo commit (ex.: notificação); devolve os eventos a publicar depois dele."""
        return ()

    async def _publicar(self, eventos: Sequence[EventoDominio]) -> None:
        if not eventos:
            return
        if self._publicador is None:
            raise RuntimeError(f"{type(self).__name__} gerou eventos de domínio, mas foi montado sem publicador.")
        for evento in eventos:
            await self._publicador.publicar(evento)
