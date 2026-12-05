"""Carregador de viatura compartilhado pelos casos de uso de frota e de despacho."""
from __future__ import annotations

from uuid import UUID

from application.ports.outbound.repositorio_viatura import RepositorioViatura
from application.use_cases._comum import obter_ou_falhar
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.viatura.entity import Viatura

MENSAGEM_NAO_ENCONTRADA = "Viatura não encontrada."
CHAVE_NAO_ENCONTRADA = "viatura.not_found"


async def carregar_viatura(repositorio: RepositorioViatura, viatura_id: UUID) -> Viatura:
    """Viatura excluída do cadastro (``ativo = false``) responde como inexistente."""
    viatura = await obter_ou_falhar(repositorio.buscar_por_id, viatura_id, MENSAGEM_NAO_ENCONTRADA, chave=CHAVE_NAO_ENCONTRADA)
    if not viatura.ativo:
        raise EntidadeNaoEncontradaError(MENSAGEM_NAO_ENCONTRADA, chave=CHAVE_NAO_ENCONTRADA)
    return viatura
