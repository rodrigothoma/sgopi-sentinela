"""Carregador de laudo pericial compartilhado pelos casos de uso de laudo."""
from __future__ import annotations

from uuid import UUID

from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from application.use_cases._comum import obter_ou_falhar
from domain.laudo.entity import LaudoPericial


async def carregar_laudo(repositorio: RepositorioLaudoPericial, laudo_id: UUID) -> LaudoPericial:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, laudo_id, "Laudo pericial não encontrado.", chave="laudo.nao_encontrado", laudo_id=str(laudo_id)
    )
