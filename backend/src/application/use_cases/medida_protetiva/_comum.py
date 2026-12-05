"""Carregador de medida protetiva compartilhado pelos casos de uso de medida protetiva."""
from __future__ import annotations

from uuid import UUID

from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.use_cases._comum import obter_ou_falhar
from domain.medida_protetiva.entity import MedidaProtetiva


async def carregar_medida(repositorio: RepositorioMedidaProtetiva, medida_id: UUID) -> MedidaProtetiva:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, medida_id, "Medida protetiva não encontrada.", chave="medida.nao_encontrada", medida_id=str(medida_id)
    )
