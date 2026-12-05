"""Caracterização da conversão de inquérito e de ocorrência vinculada para os DTOs de saída."""
from datetime import UTC, datetime
from uuid import UUID

from application.ports.inbound.interface_gerir_inqueritos import InqueritoOutput, OcorrenciaResumoInqueritoOutput
from application.use_cases.inquerito._mapeadores import para_inquerito_output, para_resumo_ocorrencia
from domain.inquerito.entity import Inquerito, StatusInquerito
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.geo import Coordenada

INQUERITO_ID = UUID("20000000-0000-0000-0000-000000000001")
DELEGADO_ID = UUID("20000000-0000-0000-0000-000000000002")
AGENTE_ID = UUID("20000000-0000-0000-0000-000000000003")
ABERTURA = datetime(2026, 11, 8, 9, 0, tzinfo=UTC)
CONCLUSAO = datetime(2026, 11, 20, 17, 30, tzinfo=UTC)
FATO = datetime(2026, 11, 7, 22, 15, tzinfo=UTC)


def _ocorrencia() -> Ocorrencia:
    return Ocorrencia.registrar(
        agente_policial_id=AGENTE_ID,
        natureza="Furto",
        descricao="Furto de veículo em via pública, sem violência.",
        localizacao="Av. Brasil, 500",
        coordenada=Coordenada(-29.78, -55.79),
        data_hora_fato=FATO,
        numero_protocolo="SGOPI-2026-000001",
        agora=ABERTURA,
        envolvidos=[Envolvido(nome="Maria", tipo=TipoEnvolvido.VITIMA)],
    )


def _inquerito(**campos: object) -> Inquerito:
    return Inquerito(
        id=INQUERITO_ID, numero="IP-2026-000001", ementa="Série de furtos no centro", delegado_id=DELEGADO_ID, data_abertura=ABERTURA, **campos
    )


def test_resumo_da_ocorrencia_vinculada() -> None:
    oc = _ocorrencia()

    assert para_resumo_ocorrencia(oc) == OcorrenciaResumoInqueritoOutput(
        id=oc.id,
        numero_protocolo="SGOPI-2026-000001",
        natureza="Furto",
        localizacao="Av. Brasil, 500",
        data_hora_fato=FATO.isoformat(),
        status=oc.status.value,
    )


def test_inquerito_em_andamento_sem_campos_de_encerramento() -> None:
    resumo = para_resumo_ocorrencia(_ocorrencia())

    assert para_inquerito_output(_inquerito(), [resumo]) == InqueritoOutput(
        id=INQUERITO_ID,
        numero="IP-2026-000001",
        ementa="Série de furtos no centro",
        delegado_id=DELEGADO_ID,
        status="EM_ANDAMENTO",
        data_abertura=ABERTURA.isoformat(),
        atualizado_em=ABERTURA.isoformat(),
        ocorrencias=[resumo],
    )


def test_inquerito_concluido_com_relatorio_e_data_de_conclusao() -> None:
    inquerito = _inquerito(
        status=StatusInquerito.CONCLUIDO, relatorio_final="Autoria comprovada.", concluido_em=CONCLUSAO, atualizado_em=CONCLUSAO
    )

    saida = para_inquerito_output(inquerito, [])

    assert (saida.status, saida.relatorio_final, saida.concluido_em, saida.atualizado_em) == (
        "CONCLUIDO",
        "Autoria comprovada.",
        CONCLUSAO.isoformat(),
        CONCLUSAO.isoformat(),
    )
    assert saida.motivo_arquivamento is None and saida.ocorrencias == []


def test_inquerito_arquivado_com_motivo() -> None:
    saida = para_inquerito_output(_inquerito(status=StatusInquerito.ARQUIVADO, motivo_arquivamento="Sem autoria.", concluido_em=CONCLUSAO), [])

    assert (saida.status, saida.motivo_arquivamento, saida.concluido_em) == ("ARQUIVADO", "Sem autoria.", CONCLUSAO.isoformat())
