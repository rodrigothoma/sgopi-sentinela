"""
Casos de uso de gestão do efetivo (sugestão #13 — RNF02): ListarUsuariosGestao, CadastrarUsuario,
AlterarPapelUsuario, DesativarUsuario e ReativarUsuario.

Regras: só o SUPERVISOR e o OPERADOR_CENTRAL executam; ninguém altera o próprio papel nem a própria situação; nada é
apagado (``ativo = false``); tudo é auditado com o estado anterior e o novo. A sessão de quem foi
desativado ou mudou de papel deixa de valer na requisição seguinte (o token é conferido contra o
cadastro a cada chamada).
"""
from __future__ import annotations

from abc import abstractmethod
from datetime import datetime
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
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.shared.exceptions import AcessoNegadoError, ConflitoError, EntidadeNaoEncontradaError, ValorInvalidoError
from domain.usuario.entity import TAMANHO_MINIMO_SENHA, Papel, Usuario, interpretar_papel
from domain.usuario.permissoes import Permissao

ENTIDADE_USUARIO = EntidadeAuditada.USUARIO


def para_gestao(u: Usuario) -> UsuarioGestaoOutput:
    return UsuarioGestaoOutput(id=u.id, nome=u.nome, login=u.login, papel=u.papel.value, ativo=u.ativo)


class ListarUsuariosGestao(InterfaceListarUsuariosGestao):
    def __init__(self, repositorio: RepositorioUsuario) -> None:
        self._repositorio = repositorio

    async def executar(self, ator: Ator) -> tuple[UsuarioGestaoOutput, ...]:
        ator.exigir(Permissao.GERIR_USUARIOS)
        return tuple(para_gestao(u) for u in await self._repositorio.listar() if u.papel != Papel.CIDADAO)


class ComandoSobreUsuario[I](ComandoAuditado[Usuario, I, UsuarioGestaoOutput]):
    """Ato do gestor sobre outra conta: nunca sobre a própria, nunca sobre a conta de sistema do cidadão."""

    entidade_auditada = ENTIDADE_USUARIO

    def __init__(
        self, repositorio: RepositorioUsuario, uow: UnidadeDeTrabalho, relogio: Relogio, auditoria: PortaAuditoria
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repositorio = repositorio

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_USUARIOS)

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> Usuario:
        if entidade_id == ator.id:
            raise AcessoNegadoError("Ninguém altera o próprio papel ou situação.", chave="usuario.proprio")
        usuario = await self._repositorio.buscar_por_id(entidade_id)
        if usuario is None or usuario.papel == Papel.CIDADAO:
            raise EntidadeNaoEncontradaError("Usuário não encontrado.", chave="usuario.nao_encontrado")
        return usuario

    async def _salvar(self, entidade: Usuario) -> None:
        await self._repositorio.salvar(entidade)

    def _estado_depois(self, entidade: Usuario, entrada: I) -> dict[str, object]:
        return {"login": entidade.login, **self._mudanca(entidade, entrada)}

    @abstractmethod
    def _mudanca(self, entidade: Usuario, entrada: I) -> dict[str, object]:
        """O que mudou, gravado em `dados_depois` ao lado do login."""

    async def _saida(self, entidade: Usuario, ator: Ator, agora: datetime) -> UsuarioGestaoOutput:
        return para_gestao(entidade)


def _motivo(entrada: AlterarSituacaoUsuarioInput) -> str | None:
    return (entrada.motivo or "").strip() or None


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
            await self._auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=self._relogio.agora(),
                    operacao=OperacaoAuditada.USUARIO_CADASTRAR,
                    entidade=ENTIDADE_USUARIO,
                    entidade_id=str(usuario.id),
                    dados_antes=None,
                    dados_depois={"login": usuario.login, "nome": usuario.nome, "papel": papel.value, "ativo": True},
                    ip=ator.ip,
                )
            )
            await self._uow.commit()
        return para_gestao(usuario)


class AlterarPapelUsuario(ComandoSobreUsuario[Papel], InterfaceAlterarPapelUsuario):
    operacao = OperacaoAuditada.USUARIO_ALTERAR_PAPEL

    async def executar(self, ator: Ator, input_dto: AlterarPapelInput) -> UsuarioGestaoOutput:
        """O papel é interpretado antes de tudo: valor inválido responde 422 sem consultar o usuário."""
        return await self._executar_comando(ator, input_dto.usuario_id, interpretar_papel(input_dto.papel))

    def _estado_antes(self, entidade: Usuario) -> dict[str, object]:
        return {"papel": entidade.papel.value}

    async def _aplicar(self, entidade: Usuario, ator: Ator, entrada: Papel, agora: datetime) -> None:
        entidade.alterar_papel(entrada)

    def _mudanca(self, entidade: Usuario, entrada: Papel) -> dict[str, object]:
        return {"papel": entrada.value}


class DesativarUsuario(ComandoSobreUsuario[AlterarSituacaoUsuarioInput], InterfaceDesativarUsuario):
    operacao = OperacaoAuditada.USUARIO_DESATIVAR

    async def executar(self, ator: Ator, input_dto: AlterarSituacaoUsuarioInput) -> UsuarioGestaoOutput:
        return await self._executar_comando(ator, input_dto.usuario_id, input_dto)

    def _estado_antes(self, entidade: Usuario) -> dict[str, object]:
        return {"ativo": entidade.ativo}

    async def _aplicar(self, entidade: Usuario, ator: Ator, entrada: AlterarSituacaoUsuarioInput, agora: datetime) -> None:
        entidade.desativar()

    def _mudanca(self, entidade: Usuario, entrada: AlterarSituacaoUsuarioInput) -> dict[str, object]:
        return {"ativo": entidade.ativo, "motivo": _motivo(entrada)}


class ReativarUsuario(ComandoSobreUsuario[AlterarSituacaoUsuarioInput], InterfaceReativarUsuario):
    operacao = OperacaoAuditada.USUARIO_REATIVAR

    async def executar(self, ator: Ator, input_dto: AlterarSituacaoUsuarioInput) -> UsuarioGestaoOutput:
        return await self._executar_comando(ator, input_dto.usuario_id, input_dto)

    def _estado_antes(self, entidade: Usuario) -> dict[str, object]:
        return {"ativo": entidade.ativo}

    async def _aplicar(self, entidade: Usuario, ator: Ator, entrada: AlterarSituacaoUsuarioInput, agora: datetime) -> None:
        entidade.reativar()

    def _mudanca(self, entidade: Usuario, entrada: AlterarSituacaoUsuarioInput) -> dict[str, object]:
        return {"ativo": entidade.ativo, "motivo": _motivo(entrada)}
