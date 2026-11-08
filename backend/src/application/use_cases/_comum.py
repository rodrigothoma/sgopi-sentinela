"""Apoio compartilhado pelos casos de uso de todos os pacotes.

Mora fora dos pacotes para que nenhum caso de uso importe outro: despacho, apreensões
e revisão carregam a ocorrência pelo mesmo atalho, sem depender de `consultar_ocorrencias`.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.repositorio_viatura import RepositorioViatura
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.viatura.entity import Viatura


async def obter_ou_falhar[T](
    busca: Callable[[UUID], Awaitable[T | None]],
    entidade_id: UUID,
    mensagem: str,
    *,
    chave: str,
    **detalhes: object,
) -> T:
    """Executa `busca(entidade_id)` e traduz a ausência em `EntidadeNaoEncontradaError` (404).

    `detalhes` segue para o corpo do erro (ex.: o id procurado), como nos `raise` manuais que substitui.
    """
    entidade = await busca(entidade_id)
    if entidade is None:
        raise EntidadeNaoEncontradaError(mensagem, chave=chave, **detalhes)
    return entidade


async def carregar_ocorrencia(repositorio: RepositorioOcorrencia, ocorrencia_id: UUID) -> Ocorrencia:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, ocorrencia_id, "Ocorrência não encontrada.", chave="ocorrencia.not_found"
    )


async def carregar_viatura(repositorio: RepositorioViatura, viatura_id: UUID) -> Viatura:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, viatura_id, "Viatura não encontrada.", chave="viatura.not_found"
    )
