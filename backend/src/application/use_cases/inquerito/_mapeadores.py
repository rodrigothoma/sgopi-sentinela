"""Conversão de inquérito e de ocorrência vinculada para os DTOs da porta de entrada."""
from __future__ import annotations

from application.ports.inbound.interface_gerir_inqueritos import InqueritoOutput, OcorrenciaResumoInqueritoOutput
from domain.inquerito.entity import Inquerito
from domain.ocorrencia.entity import Ocorrencia


def para_resumo_ocorrencia(oc: Ocorrencia) -> OcorrenciaResumoInqueritoOutput:
    return OcorrenciaResumoInqueritoOutput(
        id=oc.id,
        numero_protocolo=oc.numero_protocolo,
        natureza=oc.natureza,
        localizacao=oc.localizacao,
        data_hora_fato=oc.data_hora_fato.isoformat(),
        status=oc.status.value,
    )


def para_inquerito_output(inquerito: Inquerito, ocorrencias: list[OcorrenciaResumoInqueritoOutput]) -> InqueritoOutput:
    """Sem atualização registrada, ``atualizado_em`` repete a data de abertura."""
    return InqueritoOutput(
        id=inquerito.id,
        numero=inquerito.numero,
        ementa=inquerito.ementa,
        delegado_id=inquerito.delegado_id,
        status=inquerito.status.value,
        data_abertura=inquerito.data_abertura.isoformat(),
        atualizado_em=(inquerito.atualizado_em or inquerito.data_abertura).isoformat(),
        ocorrencias=ocorrencias,
        relatorio_final=inquerito.relatorio_final,
        motivo_arquivamento=inquerito.motivo_arquivamento,
        concluido_em=inquerito.concluido_em.isoformat() if inquerito.concluido_em else None,
    )
