"""Casos de uso das notificações in-app do usuário (RF05, RF09, RF10)."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_notificacoes import (
    InterfaceListarNotificacoes,
    InterfaceMarcarNotificacaoLida,
    InterfaceMarcarTodasNotificacoesLidas,
    NotificacaoOutput,
)
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases.notificacao._mapeadores import para_notificacao_output
from domain.shared.exceptions import EntidadeNaoEncontradaError


class ListarNotificacoes(InterfaceListarNotificacoes):
    def __init__(self, repositorio: RepositorioNotificacao) -> None:
        self._repo = repositorio

    async def executar(
        self,
        ator: Ator,
        apenas_nao_lidas: bool = False,
        limite: int = 50,
        offset: int = 0,
    ) -> tuple[list[NotificacaoOutput], int]:
        papel = ator.papel.value
        notificacoes = await self._repo.listar(
            usuario_id=ator.id,
            papel=papel,
            apenas_nao_lidas=apenas_nao_lidas,
            limite=limite,
            offset=offset,
        )
        total_nao_lidas = await self._repo.contar_nao_lidas(usuario_id=ator.id, papel=papel)
        return [para_notificacao_output(n) for n in notificacoes], total_nao_lidas


class MarcarNotificacaoLida(InterfaceMarcarNotificacaoLida):
    def __init__(self, repositorio: RepositorioNotificacao, relogio: Relogio, uow: UnidadeDeTrabalho) -> None:
        self._repo = repositorio
        self._relogio = relogio
        self._uow = uow

    async def executar(self, notificacao_id: UUID, ator: Ator) -> NotificacaoOutput:
        """A leitura é registrada só para o ator; notificação de outro destinatário é 404 (não vaza existência)."""
        notificacao = await self._repo.buscar_por_id(notificacao_id)
        if notificacao is None or not notificacao.destinada_a(ator.id, ator.papel.value):
            raise EntidadeNaoEncontradaError("Notificação não encontrada.", chave="generic.not_found")
        agora = self._relogio.agora()
        notificacao.marcar_lida(agora)
        async with self._uow:
            await self._repo.registrar_leitura(notificacao.id, ator.id, agora)
            await self._uow.commit()
        return para_notificacao_output(notificacao)


class MarcarTodasNotificacoesLidas(InterfaceMarcarTodasNotificacoesLidas):
    def __init__(self, repositorio: RepositorioNotificacao, relogio: Relogio, uow: UnidadeDeTrabalho) -> None:
        self._repo = repositorio
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator) -> int:
        async with self._uow:
            marcadas = await self._repo.marcar_todas_lidas(ator.id, ator.papel.value, self._relogio.agora())
            await self._uow.commit()
        return marcadas
