"""Carregadores compartilhados pelos casos de uso de inquérito."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.interface_gerir_inqueritos import OcorrenciaResumoInqueritoOutput
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.inquerito._mapeadores import para_resumo_ocorrencia
from domain.inquerito.entity import Inquerito


async def carregar_inquerito(repositorio: RepositorioInquerito, inquerito_id: UUID) -> Inquerito:
    return await obter_ou_falhar(
        repositorio.buscar_por_id, inquerito_id, "Inquérito não encontrado.", chave="inquerito.nao_encontrado", inquerito_id=str(inquerito_id)
    )


async def resumos_das_ocorrencias(repositorio: RepositorioOcorrencia, inquerito: Inquerito) -> list[OcorrenciaResumoInqueritoOutput]:
    """Resumo das ocorrências vinculadas, na ordem do vínculo; vínculo para ocorrência inexistente é ignorado."""
    resumos = []
    for oc_id in inquerito.ocorrencias_ids:
        oc = await repositorio.buscar_por_id(oc_id)
        if oc:
            resumos.append(para_resumo_ocorrencia(oc))
    return resumos
