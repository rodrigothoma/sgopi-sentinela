"""Conversão ComunicacaoInteragencias → ComunicacaoInteragenciasOutput."""
from application.ports.inbound.interface_comunicacoes_interagencias import ComunicacaoInteragenciasOutput
from domain.interagencias.entity import ComunicacaoInteragencias


def para_comunicacao_output(c: ComunicacaoInteragencias) -> ComunicacaoInteragenciasOutput:
    return ComunicacaoInteragenciasOutput(
        id=c.id,
        numero_oficio=c.numero_oficio,
        departamento_origem=c.departamento_origem,
        departamentos_destinatarios=list(c.departamentos_destinatarios),
        remetente_id=c.remetente_id,
        assunto=c.assunto,
        corpo=c.corpo,
        protocolo_ocorrencia=c.protocolo_ocorrencia,
        nivel_sigilo=c.nivel_sigilo.value,
        prioridade=c.prioridade.value,
        status_entrega=c.status_entrega.value,
        mensagem_pai_id=c.mensagem_pai_id,
        criada_em=c.criada_em.isoformat(),
    )
