"""Casos de uso para Gestão de Notificações e Alertas (RF05, RF09, RF10)."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_notificacoes import (
    InterfaceCriarNotificacao,
    InterfaceListarNotificacoes,
    InterfaceMarcarNotificacaoLida,
    InterfaceMarcarTodasNotificacoesLidas,
    ListaNotificacoesOutput,
    NotificacaoOutput,
)
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases.notificacao._mapeadores import para_notificacao_output
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.notificacao.eventos import notificacao_emitida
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
    ) -> ListaNotificacoesOutput:
        papel_str = ator.papel.value
        notificacoes = await self._repo.listar(
            usuario_id=ator.id,
            papel=papel_str,
            apenas_nao_lidas=apenas_nao_lidas,
            limite=limite,
            offset=offset,
        )
        total_nao_lidas = await self._repo.contar_nao_lidas(usuario_id=ator.id, papel=papel_str)
        return ListaNotificacoesOutput([para_notificacao_output(n) for n in notificacoes], total_nao_lidas)


class MarcarNotificacaoLida(InterfaceMarcarNotificacaoLida):
    def __init__(
        self,
        repositorio: RepositorioNotificacao,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo = repositorio
        self._relogio = relogio
        self._uow = uow

    async def executar(self, notificacao_id: UUID, ator: Ator) -> NotificacaoOutput:
        """A leitura é registrada só para o ator; notificação de outro destinatário é 404 (não vaza existência)."""
        notif = await self._repo.obter_por_id(notificacao_id)
        if notif is None or not notif.destinada_a(ator.id, ator.papel.value):
            raise EntidadeNaoEncontradaError("Notificação não encontrada.", chave="generic.not_found")
        agora = self._relogio.agora()
        notif.marcar_lida(agora)
        async with self._uow:
            await self._repo.registrar_leitura(notif.id, ator.id, agora)
            await self._uow.commit()
        return para_notificacao_output(notif)


class MarcarTodasNotificacoesLidas(InterfaceMarcarTodasNotificacoesLidas):
    def __init__(
        self,
        repositorio: RepositorioNotificacao,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo = repositorio
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator) -> int:
        agora = self._relogio.agora()
        async with self._uow:
            res = await self._repo.marcar_todas_lidas(ator.id, ator.papel.value, agora)
            await self._uow.commit()
        return res


class CriarNotificacao(InterfaceCriarNotificacao):
    """Caso de uso interno para emitir e publicar notificações no ecossistema."""

    def __init__(
        self,
        repositorio: RepositorioNotificacao,
        publicador: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo = repositorio
        self._publicador = publicador
        self._relogio = relogio
        self._uow = uow

    async def executar(
        self,
        *,
        titulo: str,
        mensagem: str,
        tipo: TipoNotificacao | str = TipoNotificacao.SISTEMA,
        prioridade: PrioridadeNotificacao | str = PrioridadeNotificacao.MEDIA,
        usuario_id: UUID | None = None,
        papel_destinatario: str | None = None,
        departamento_destinatario: str | None = None,
        link: str | None = None,
        metadados: dict | None = None,
    ) -> NotificacaoOutput:
        agora = self._relogio.agora()
        notificacao = Notificacao.criar(
            titulo=titulo,
            mensagem=mensagem,
            tipo=tipo,
            prioridade=prioridade,
            usuario_id=usuario_id,
            papel_destinatario=papel_destinatario,
            departamento_destinatario=departamento_destinatario,
            link=link,
            metadados=metadados,
            instante=agora,
        )
        async with self._uow:
            salva = await self._repo.salvar(notificacao)
            await self._uow.commit()

        await self._publicador.publicar(notificacao_emitida(salva))
        return para_notificacao_output(salva)
