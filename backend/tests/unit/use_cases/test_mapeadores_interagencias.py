"""Caracterização da conversão de ofício interagências para o DTO de saída."""
from datetime import UTC, datetime
from uuid import UUID

from application.ports.inbound.interface_comunicacoes_interagencias import ComunicacaoInteragenciasOutput
from application.use_cases.interagencias._mapeadores import para_comunicacao_output
from domain.interagencias.entity import ComunicacaoInteragencias

REMETENTE_ID = UUID("50000000-0000-0000-0000-000000000001")
PAI_ID = UUID("50000000-0000-0000-0000-000000000002")
CRIADA_EM = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def test_converte_oficio_com_enums_em_texto_e_instante_em_iso() -> None:
    oficio = ComunicacaoInteragencias.criar(
        numero_oficio="OFI-2026-000001",
        departamento_origem="POLICIA_CIVIL",
        departamentos_destinatarios=["POLICIA_MILITAR"],
        remetente_id=REMETENTE_ID,
        assunto="Re: Apoio em diligência",
        corpo="Solicitamos apoio ostensivo na diligência de amanhã.",
        protocolo_ocorrencia="BO-2026-000001",
        nivel_sigilo="RESERVADO",
        prioridade="ALTA",
        mensagem_pai_id=PAI_ID,
        instante=CRIADA_EM,
    )

    assert para_comunicacao_output(oficio) == ComunicacaoInteragenciasOutput(
        id=oficio.id,
        numero_oficio="OFI-2026-000001",
        departamento_origem="POLICIA_CIVIL",
        departamentos_destinatarios=["POLICIA_MILITAR"],
        remetente_id=REMETENTE_ID,
        assunto="Re: Apoio em diligência",
        corpo="Solicitamos apoio ostensivo na diligência de amanhã.",
        protocolo_ocorrencia="BO-2026-000001",
        nivel_sigilo="RESERVADO",
        prioridade="ALTA",
        status_entrega="ENTREGUE",
        mensagem_pai_id=PAI_ID,
        criada_em=CRIADA_EM.isoformat(),
    )
