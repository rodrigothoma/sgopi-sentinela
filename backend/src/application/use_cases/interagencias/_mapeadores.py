"""Conversão de ofício interagências para o DTO de saída das portas de entrada."""
from __future__ import annotations

from application.ports.inbound.interface_comunicacoes_interagencias import ComunicacaoInteragenciasOutput
from domain.interagencias.entity import ComunicacaoInteragencias


def para_comunicacao_output(oficio: ComunicacaoInteragencias) -> ComunicacaoInteragenciasOutput:
    return ComunicacaoInteragenciasOutput(
        id=oficio.id,
        numero_oficio=oficio.numero_oficio,
        departamento_origem=oficio.departamento_origem,
        departamentos_destinatarios=list(oficio.departamentos_destinatarios),
        remetente_id=oficio.remetente_id,
        assunto=oficio.assunto,
        corpo=oficio.corpo,
        protocolo_ocorrencia=oficio.protocolo_ocorrencia,
        nivel_sigilo=oficio.nivel_sigilo.value,
        prioridade=oficio.prioridade.value,
        status_entrega=oficio.status_entrega.value,
        mensagem_pai_id=oficio.mensagem_pai_id,
        criada_em=oficio.criada_em.isoformat(),
    )
