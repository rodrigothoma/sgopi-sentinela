"""Caso de uso: ListarUsuarios (RF12) — efetivo ativo para a tela inicial."""
from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_listar_usuarios import InterfaceListarUsuarios, UsuarioOutput
from application.ports.outbound.repositorio_usuario import RepositorioUsuario
from application.use_cases.usuario._mapeadores import para_usuario_output
from domain.usuario.permissoes import Permissao


class ListarUsuarios(InterfaceListarUsuarios):
    def __init__(self, repositorio: RepositorioUsuario) -> None:
        self._repositorio = repositorio

    async def executar(self, ator: Ator) -> tuple[UsuarioOutput, ...]:
        ator.exigir(Permissao.CONSULTAR_USUARIOS)
        # Usuários inativos não fazem parte do efetivo exibido
        return tuple(para_usuario_output(u) for u in await self._repositorio.listar() if u.ativo)
