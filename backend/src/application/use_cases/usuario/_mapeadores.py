"""Conversão Usuario → UsuarioOutput (sem `senha_hash`), comum ao login e à listagem do efetivo."""
from application.ports.inbound.interface_listar_usuarios import UsuarioOutput
from domain.usuario.entity import Usuario


def para_usuario_output(usuario: Usuario) -> UsuarioOutput:
    return UsuarioOutput(id=usuario.id, nome=usuario.nome, login=usuario.login, papel=usuario.papel.value)
