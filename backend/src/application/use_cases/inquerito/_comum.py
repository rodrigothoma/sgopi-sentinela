"""Carregador de inquérito compartilhado pelos casos de uso de inquérito."""
from __future__ import annotations

from uuid import UUID

from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.use_cases._comum import obter_ou_falhar
from domain.inquerito.entity import Inquerito


async def carregar_inquerito(repositorio: RepositorioInquerito, inquerito_id: UUID) -> Inquerito:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, inquerito_id, "Inquérito não encontrado.", chave="inquerito.nao_encontrado", inquerito_id=str(inquerito_id)
    )
