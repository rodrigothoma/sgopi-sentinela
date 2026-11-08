"""Porta de entrada: InterfaceAutenticarUsuario (RNF02)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from application.ports.inbound.interface_listar_usuarios import UsuarioOutput


@dataclass(frozen=True)
class AutenticarInput:
    login: str
    senha: str
    ip: str | None = None


@dataclass(frozen=True)
class AutenticarOutput:
    access_token: str
    token_type: str
    expira_em: str  # ISO 8601
    usuario: UsuarioOutput


class InterfaceAutenticarUsuario(ABC):
    @abstractmethod
    async def executar(self, input_dto: AutenticarInput) -> AutenticarOutput: ...
