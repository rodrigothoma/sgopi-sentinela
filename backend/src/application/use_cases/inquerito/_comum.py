"""Leituras compartilhadas pelos casos de uso de inquérito."""
from application.ports.inbound.interface_gerir_inqueritos import OcorrenciaResumoInqueritoOutput
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases.inquerito._mapeadores import para_resumo_ocorrencia
from domain.inquerito.entity import Inquerito


async def resumos_vinculados(
    repositorio: RepositorioOcorrencia, inquerito: Inquerito
) -> list[OcorrenciaResumoInqueritoOutput]:
    """Resumo das ocorrências vinculadas, na ordem do vínculo; ids sem ocorrência na base são ignorados."""
    resumos: list[OcorrenciaResumoInqueritoOutput] = []
    for ocorrencia_id in inquerito.ocorrencias_ids:
        ocorrencia = await repositorio.buscar_por_id(ocorrencia_id)
        if ocorrencia is not None:
            resumos.append(para_resumo_ocorrencia(ocorrencia))
    return resumos
