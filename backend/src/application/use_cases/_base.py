"""Template Method dos comandos que alteram um agregado existente e deixam rastro de auditoria (RNF03).

Os passos são sempre os mesmos e nesta ordem: autorizar; dentro da transação carregar, guardar o
estado anterior, aplicar a regra do domínio, salvar, auditar e gravar efeitos colaterais (ex.:
notificação ao autor); confirmar; só então publicar os eventos e montar a saída. Se qualquer passo
dentro da transação falhar, nada é confirmado, auditado nem publicado.

Cada comando concreto preenche apenas os ganchos que variam.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import ClassVar, Protocol
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.shared.eventos import EventoDominio


class _ComId(Protocol):
    id: UUID


class ComandoAuditado[E: _ComId, I, S](ABC):
    """`E` é o agregado, `I` a entrada já validada pela borda e `S` a saída do caso de uso."""

    operacao: ClassVar[OperacaoAuditada]
    entidade_auditada: ClassVar[EntidadeAuditada]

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

    async def _executar_comando(self, ator: Ator, entidade_id: UUID, entrada: I) -> S:
        self._autorizar(ator)
        agora = self._relogio.agora()
        async with self._uow:
            entidade = await self._carregar(ator, entidade_id)
            antes = self._estado_antes(entidade)
            await self._aplicar(entidade, ator, entrada, agora)
            await self._salvar(entidade)
            await self._auditoria.registrar(self._registro(entidade, ator, antes, entrada, agora))
            efeitos = await self._efeitos_na_transacao(entidade, ator, agora)
            await self._uow.commit()
        await self._publicar([*self._eventos(entidade, agora), *efeitos])
        return await self._saida(entidade, ator, agora)

    # --- ganchos obrigatórios -------------------------------------------------
    @abstractmethod
    def _autorizar(self, ator: Ator) -> None:
        """Recusa com `AcessoNegadoError` antes de abrir a transação."""

    @abstractmethod
    async def _carregar(self, ator: Ator, entidade_id: UUID) -> E:
        """Busca o agregado (404 com a chave do domínio quando não existe)."""

    @abstractmethod
    async def _aplicar(self, entidade: E, ator: Ator, entrada: I, agora: datetime) -> None:
        """Chama a regra do domínio; erros de negócio aqui desfazem a transação."""

    @abstractmethod
    async def _salvar(self, entidade: E) -> None: ...

    @abstractmethod
    def _estado_depois(self, entidade: E, entrada: I) -> dict[str, object]:
        """`dados_depois` do registro de auditoria."""

    @abstractmethod
    async def _saida(self, entidade: E, ator: Ator, agora: datetime) -> S: ...

    # --- ganchos opcionais ----------------------------------------------------
    def _estado_antes(self, entidade: E) -> dict[str, object] | None:
        """`dados_antes` da auditoria, capturado antes de `_aplicar` (None quando não há o que comparar)."""
        return None

    async def _efeitos_na_transacao(self, entidade: E, ator: Ator, agora: datetime) -> list[EventoDominio]:
        """Gravações extras na mesma transação; devolve os eventos que elas geram para publicar após o commit."""
        return []

    def _eventos(self, entidade: E, agora: datetime) -> list[EventoDominio]:
        """Eventos do próprio comando, publicados antes dos eventos dos efeitos."""
        return []

    # --- passos fixos ---------------------------------------------------------
    def _registro(
        self, entidade: E, ator: Ator, antes: dict[str, object] | None, entrada: I, agora: datetime
    ) -> RegistroAuditoria:
        return RegistroAuditoria(
            quem=ator.id,
            quando=agora,
            operacao=self.operacao,
            entidade=self.entidade_auditada,
            entidade_id=str(entidade.id),
            dados_antes=antes,
            dados_depois=self._estado_depois(entidade, entrada),
            ip=ator.ip,
        )

    async def _publicar(self, eventos: list[EventoDominio]) -> None:
        if self._publicador is None:
            return
        for evento in eventos:
            await self._publicador.publicar(evento)
