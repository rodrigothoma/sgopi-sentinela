"""
Casos de uso de gestão do efetivo (sugestão #13 — RNF02): ListarUsuariosGestao, CadastrarUsuario,
AlterarPapelUsuario, DesativarUsuario e ReativarUsuario.

Regras: só o SUPERVISOR e o OPERADOR_CENTRAL executam; ninguém altera o próprio papel nem a própria situação; nada é
apagado (``ativo = false``); tudo é auditado com o estado anterior e o novo. A sessão de quem foi
desativado ou mudou de papel deixa de valer na requisição seguinte (o token é conferido contra o
cadastro a cada chamada).
"""
from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_usuarios import (
    AlterarPapelInput,
    AlterarSituacaoUsuarioInput,
    CadastrarUsuarioInput,
    InterfaceAlterarPapelUsuario,
    InterfaceCadastrarUsuario,
    InterfaceDesativarUsuario,
    InterfaceListarUsuariosGestao,
    InterfaceReativarUsuario,
    UsuarioGestaoOutput,
)
from application.ports.outbound.hasher_senha import HasherSenha
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_usuario import RepositorioUsuario
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from domain.auditoria.evento import EventoAuditoria
from domain.shared.exceptions import AcessoNegadoError, ConflitoError, EntidadeNaoEncontradaError, ValorInvalidoError
from domain.usuario.auditoria import (
    PapelUsuarioAlterado,
    UsuarioCadastrado,
    UsuarioDesativado,
    UsuarioReativado,
)
from domain.usuario.entity import TAMANHO_MINIMO_SENHA, Papel, Usuario, interpretar_papel
from domain.usuario.permissoes import Permissao


def para_gestao(u: Usuario) -> UsuarioGestaoOutput:
    return UsuarioGestaoOutput(id=u.id, nome=u.nome, login=u.login, papel=u.papel.value, ativo=u.ativo)


class _PedidoAlteracao(Protocol):
    usuario_id: UUID


class ListarUsuariosGestao(InterfaceListarUsuariosGestao):
    def __init__(self, repositorio: RepositorioUsuario) -> None:
        self._repositorio = repositorio

    async def executar(self, ator: Ator) -> tuple[UsuarioGestaoOutput, ...]:
        ator.exigir(Permissao.GERIR_USUARIOS)
        return tuple(para_gestao(u) for u in await self._repositorio.listar() if u.papel != Papel.CIDADAO)


class _AlteracaoUsuario[D: _PedidoAlteracao](ComandoAuditado[Usuario, D, UsuarioGestaoOutput]):
    """Alteração auditada de um usuário existente; o gestor não age sobre a própria conta."""

    def __init__(
        self, repositorio: RepositorioUsuario, uow: UnidadeDeTrabalho, relogio: Relogio, auditoria: PortaAuditoria
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repositorio = repositorio

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_USUARIOS)

    async def _carregar(self, ator: Ator, dados: D) -> Usuario:
        if dados.usuario_id == ator.id:
            raise AcessoNegadoError("Ninguém altera o próprio papel ou situação.", chave="usuario.proprio")
        usuario = await self._repositorio.buscar_por_id(dados.usuario_id)
        if usuario is None or usuario.papel == Papel.CIDADAO:
            raise EntidadeNaoEncontradaError("Usuário não encontrado.", chave="usuario.nao_encontrado")
        return usuario

    async def _salvar(self, entidade: Usuario) -> None:
        await self._repositorio.salvar(entidade)

    async def _saida(self, entidade: Usuario, ator: Ator, agora: datetime) -> UsuarioGestaoOutput:
        return para_gestao(entidade)


class CadastrarUsuario(InterfaceCadastrarUsuario):
    def __init__(
        self,
        repositorio: RepositorioUsuario,
        uow: UnidadeDeTrabalho,
        relogio: Relogio,
        auditoria: PortaAuditoria,
        hasher: HasherSenha,
    ) -> None:
        self._repositorio = repositorio
        self._uow = uow
        self._relogio = relogio
        self._auditoria = auditoria
        self._hasher = hasher

    async def executar(self, ator: Ator, input_dto: CadastrarUsuarioInput) -> UsuarioGestaoOutput:
        ator.exigir(Permissao.GERIR_USUARIOS)
        papel = interpretar_papel(input_dto.papel)
        if len(input_dto.senha or "") < TAMANHO_MINIMO_SENHA:
            raise ValorInvalidoError(
                f"A senha inicial deve ter ao menos {TAMANHO_MINIMO_SENHA} caracteres.",
                chave="usuario.senha_curta",
                minimo=TAMANHO_MINIMO_SENHA,
            )
        usuario = Usuario.cadastrar(
            nome=input_dto.nome, login=input_dto.login, senha_hash=self._hasher.gerar_hash(input_dto.senha), papel=papel
        )
        async with self._uow:
            if await self._repositorio.buscar_por_login(usuario.login) is not None:
                raise ConflitoError("Login já está em uso.", chave="usuario.login_em_uso")
            await self._repositorio.salvar(usuario)
            await self._auditoria.registrar(UsuarioCadastrado.de(usuario), ator.contexto_auditoria(self._relogio.agora()))
            await self._uow.commit()
        return para_gestao(usuario)


class AlterarPapelUsuario(_AlteracaoUsuario[AlterarPapelInput], InterfaceAlterarPapelUsuario):
    async def _aplicar(self, entidade: Usuario, ator: Ator, dados: AlterarPapelInput, agora: datetime) -> EventoAuditoria:
        anterior = entidade.alterar_papel(interpretar_papel(dados.papel))
        return PapelUsuarioAlterado.de(entidade, anterior=anterior)


class DesativarUsuario(_AlteracaoUsuario[AlterarSituacaoUsuarioInput], InterfaceDesativarUsuario):
    async def _aplicar(self, entidade: Usuario, ator: Ator, dados: AlterarSituacaoUsuarioInput, agora: datetime) -> EventoAuditoria:
        entidade.desativar()
        return UsuarioDesativado.de(entidade, dados.motivo)


class ReativarUsuario(_AlteracaoUsuario[AlterarSituacaoUsuarioInput], InterfaceReativarUsuario):
    async def _aplicar(self, entidade: Usuario, ator: Ator, dados: AlterarSituacaoUsuarioInput, agora: datetime) -> EventoAuditoria:
        entidade.reativar()
        return UsuarioReativado.de(entidade, dados.motivo)
