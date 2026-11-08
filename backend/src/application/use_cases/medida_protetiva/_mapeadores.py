"""Conversão MedidaProtetiva → MedidaProtetivaOutput, comum a concessão, consulta, renovação e revogação."""
from datetime import date

from application.ports.inbound.interface_gerir_medidas_protetivas import MedidaProtetivaOutput
from domain.medida_protetiva.entity import MedidaProtetiva


def para_medida_output(medida: MedidaProtetiva, *, hoje: date) -> MedidaProtetivaOutput:
    """`hoje` é a data operacional (fuso da delegacia), base dos dias restantes até o vencimento."""
    alerta = medida.alerta_vencimento_enviado_em
    return MedidaProtetivaOutput(
        id=medida.id,
        numero_referencia=medida.numero_referencia,
        ocorrencia_id=medida.ocorrencia_id,
        delegado_id=medida.delegado_id,
        vitima_id=medida.vitima_id,
        agressor_id=medida.agressor_id,
        tipos_restricao=medida.tipos_restricao,
        distancia_minima_metros=medida.distancia_minima_metros,
        data_inicio=medida.data_inicio.isoformat(),
        prazo_dias=medida.prazo_dias,
        data_vencimento=medida.data_vencimento.isoformat(),
        dias_restantes=medida.dias_restantes(hoje),
        status=medida.status.value,
        condicoes_especificas=medida.condicoes_especificas,
        motivo_revogacao=medida.motivo_revogacao,
        justificativa_renovacao=medida.justificativa_renovacao,
        criada_em=medida.criada_em.isoformat(),
        alerta_vencimento_enviado_em=alerta.isoformat() if alerta else None,
    )
