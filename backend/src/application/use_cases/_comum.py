"""Blocos compartilhados pelos casos de uso de todos os pacotes."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from domain.shared.exceptions import EntidadeNaoEncontradaError


async def obter_ou_falhar[T](
    busca: Callable[[UUID], Awaitable[T | None]],
    entidade_id: UUID,
    mensagem: str,
    *,
    chave: str,
    **detalhes: object,
) -> T:
    """Carrega a entidade pela ``busca`` do repositório ou lança ``EntidadeNaoEncontradaError`` (HTTP 404).

    Os ``detalhes`` seguem no corpo da resposta de erro, como nas exceções lançadas à mão.
    """
    entidade = await busca(entidade_id)
    if entidade is None:
        raise EntidadeNaoEncontradaError(mensagem, chave=chave, **detalhes)
    return entidade
