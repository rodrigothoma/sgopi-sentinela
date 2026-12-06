"""Caracterização da conversão de medida protetiva para o DTO de saída."""
from datetime import UTC, date, datetime
from uuid import UUID

from application.ports.inbound.interface_gerir_medidas_protetivas import MedidaProtetivaOutput
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.medida_protetiva.entity import MedidaProtetiva

OCORRENCIA_ID = UUID("30000000-0000-0000-0000-000000000001")
DELEGADO_ID = UUID("30000000-0000-0000-0000-000000000002")
VITIMA_ID = UUID("30000000-0000-0000-0000-000000000003")
AGRESSOR_ID = UUID("30000000-0000-0000-0000-000000000004")
CONCEDIDA_EM = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)
ALERTA_EM = datetime(2027, 2, 4, 8, 0, tzinfo=UTC)


def _medida() -> MedidaProtetiva:
    return MedidaProtetiva.conceder(
        numero_referencia="MP-2026-000001",
        ocorrencia_id=OCORRENCIA_ID,
        delegado_id=DELEGADO_ID,
        vitima_id=VITIMA_ID,
        agressor_id=AGRESSOR_ID,
        tipos_restricao=["PROIBICAO_DE_CONTATO", "LIMITE_DISTANCIA_METROS"],
        data_inicio=date(2026, 11, 9),
        prazo_dias=90,
        instante=CONCEDIDA_EM,
        distancia_minima_metros=300,
        condicoes_especificas="Não frequentar o local de trabalho da vítima.",
    )


def test_mapeia_medida_concedida_com_todos_os_campos() -> None:
    medida = _medida()

    assert para_medida_output(medida, date(2026, 11, 19)) == MedidaProtetivaOutput(
        id=medida.id,
        numero_referencia="MP-2026-000001",
        ocorrencia_id=OCORRENCIA_ID,
        delegado_id=DELEGADO_ID,
        vitima_id=VITIMA_ID,
        agressor_id=AGRESSOR_ID,
        tipos_restricao=["PROIBICAO_DE_CONTATO", "LIMITE_DISTANCIA_METROS"],
        distancia_minima_metros=300,
        data_inicio="2026-11-09",
        prazo_dias=90,
        data_vencimento="2027-02-07",
        dias_restantes=80,
        status="ATIVA",
        condicoes_especificas="Não frequentar o local de trabalho da vítima.",
        motivo_revogacao=None,
        justificativa_renovacao=None,
        criada_em=CONCEDIDA_EM.isoformat(),
        alerta_vencimento_enviado_em=None,
    )


def test_inclui_a_data_do_alerta_de_vencimento_ja_enviado() -> None:
    medida = _medida()
    medida.marcar_alerta_vencimento_enviado(ALERTA_EM)

    assert para_medida_output(medida, date(2027, 2, 4)).alerta_vencimento_enviado_em == ALERTA_EM.isoformat()


def test_dias_restantes_negativos_depois_do_vencimento() -> None:
    assert para_medida_output(_medida(), date(2027, 2, 10)).dias_restantes == -3
