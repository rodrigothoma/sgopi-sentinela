"""Caracterização das conversões de medida protetiva e inquérito para os DTOs de saída."""
from datetime import UTC, date, datetime
from uuid import UUID

from application.ports.inbound.interface_gerir_inqueritos import InqueritoOutput, OcorrenciaResumoInqueritoOutput
from application.ports.inbound.interface_gerir_medidas_protetivas import MedidaProtetivaOutput
from application.use_cases.inquerito._mapeadores import para_inquerito_output, para_resumo_ocorrencia
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.inquerito.entity import Inquerito
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.geo import Coordenada

ID_MEDIDA = UUID("20000000-0000-0000-0000-000000000001")
ID_OCORRENCIA = UUID("20000000-0000-0000-0000-000000000002")
ID_DELEGADO = UUID("20000000-0000-0000-0000-000000000003")
ID_VITIMA = UUID("20000000-0000-0000-0000-000000000004")
ID_AGRESSOR = UUID("20000000-0000-0000-0000-000000000005")
ID_INQUERITO = UUID("20000000-0000-0000-0000-000000000006")
ID_AGENTE = UUID("20000000-0000-0000-0000-000000000007")
CONCEDIDA_EM = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
ALERTA_EM = datetime(2026, 11, 7, 8, 0, tzinfo=UTC)


def _medida() -> MedidaProtetiva:
    medida = MedidaProtetiva.conceder(
        numero_referencia="MP-2026-000001",
        ocorrencia_id=ID_OCORRENCIA,
        delegado_id=ID_DELEGADO,
        vitima_id=ID_VITIMA,
        agressor_id=ID_AGRESSOR,
        tipos_restricao=["AFASTAMENTO_DO_LAR"],
        data_inicio=date(2026, 11, 1),
        prazo_dias=10,
        instante=CONCEDIDA_EM,
        distancia_minima_metros=300,
    )
    medida.id = ID_MEDIDA
    return medida


def test_mapeia_medida_com_todos_os_campos_e_dias_restantes_pela_data_informada() -> None:
    medida = _medida()
    medida.marcar_alerta_vencimento_enviado(ALERTA_EM)

    saida = para_medida_output(medida, hoje=date(2026, 11, 8))

    assert saida == MedidaProtetivaOutput(
        id=ID_MEDIDA,
        numero_referencia="MP-2026-000001",
        ocorrencia_id=ID_OCORRENCIA,
        delegado_id=ID_DELEGADO,
        vitima_id=ID_VITIMA,
        agressor_id=ID_AGRESSOR,
        tipos_restricao=["AFASTAMENTO_DO_LAR"],
        distancia_minima_metros=300,
        data_inicio="2026-11-01",
        prazo_dias=10,
        data_vencimento=medida.data_vencimento.isoformat(),
        dias_restantes=medida.dias_restantes(date(2026, 11, 8)),
        status="ATIVA",
        condicoes_especificas=None,
        motivo_revogacao=None,
        justificativa_renovacao=None,
        criada_em="2026-11-01T09:00:00+00:00",
        alerta_vencimento_enviado_em="2026-11-07T08:00:00+00:00",
    )


def _ocorrencia() -> Ocorrencia:
    oc = Ocorrencia.registrar(
        agente_policial_id=ID_AGENTE,
        natureza="Furto",
        descricao="Furto de bicicleta em frente à escola durante a tarde.",
        localizacao="Rua dos Andradas, 120",
        coordenada=Coordenada(-29.784, -55.793),
        data_hora_fato=datetime(2026, 10, 31, 15, 0, tzinfo=UTC),
        numero_protocolo="SGOPI-2026-000001",
        agora=CONCEDIDA_EM,
        envolvidos=[Envolvido(nome="Maria", tipo=TipoEnvolvido.VITIMA)],
    )
    oc.id = ID_OCORRENCIA
    return oc


def test_mapeia_resumo_da_ocorrencia_vinculada() -> None:
    assert para_resumo_ocorrencia(_ocorrencia()) == OcorrenciaResumoInqueritoOutput(
        id=ID_OCORRENCIA,
        numero_protocolo="SGOPI-2026-000001",
        natureza="Furto",
        localizacao="Rua dos Andradas, 120",
        data_hora_fato="2026-10-31T15:00:00+00:00",
        status="AGUARDANDO_REVISAO",
    )


def test_mapeia_inquerito_novo_usando_a_abertura_como_atualizacao() -> None:
    inquerito = Inquerito.instaurar(
        numero="IP-2026-000001", ementa="Série de furtos no centro da cidade", delegado_id=ID_DELEGADO, instante=CONCEDIDA_EM
    )
    inquerito.id = ID_INQUERITO
    inquerito.atualizado_em = None
    resumo = para_resumo_ocorrencia(_ocorrencia())

    assert para_inquerito_output(inquerito, [resumo]) == InqueritoOutput(
        id=ID_INQUERITO,
        numero="IP-2026-000001",
        ementa="Série de furtos no centro da cidade",
        delegado_id=ID_DELEGADO,
        status="EM_ANDAMENTO",
        data_abertura="2026-11-01T09:00:00+00:00",
        atualizado_em="2026-11-01T09:00:00+00:00",
        ocorrencias=[resumo],
        relatorio_final=None,
        motivo_arquivamento=None,
        concluido_em=None,
    )


def test_mapeia_inquerito_concluido() -> None:
    inquerito = Inquerito.instaurar(
        numero="IP-2026-000002", ementa="Série de furtos no centro da cidade", delegado_id=ID_DELEGADO, instante=CONCEDIDA_EM
    )
    inquerito.concluir("Relatório final com indiciamento dos autores identificados.", ALERTA_EM)

    saida = para_inquerito_output(inquerito, [])

    assert saida.status == inquerito.status.value
    assert saida.relatorio_final == inquerito.relatorio_final
    assert saida.concluido_em == "2026-11-07T08:00:00+00:00"
    assert saida.atualizado_em == "2026-11-07T08:00:00+00:00"
