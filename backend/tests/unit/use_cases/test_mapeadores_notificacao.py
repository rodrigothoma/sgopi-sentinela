"""Caracterização da conversão de notificação para o DTO de saída."""
from datetime import UTC, datetime
from uuid import UUID

from application.ports.inbound.interface_notificacoes import NotificacaoOutput
from application.use_cases.notificacao._mapeadores import para_notificacao_output
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao

USUARIO_ID = UUID("40000000-0000-0000-0000-000000000001")
CRIADA_EM = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
LIDA_EM = datetime(2026, 12, 4, 10, 30, tzinfo=UTC)


def _notificacao() -> Notificacao:
    return Notificacao.criar(
        titulo="Nova Ocorrência",
        mensagem="Ocorrência registrada no plantão.",
        tipo=TipoNotificacao.NOVA_OCORRENCIA,
        prioridade=PrioridadeNotificacao.ALTA,
        usuario_id=USUARIO_ID,
        papel_destinatario="DELEGADO",
        departamento_destinatario="POLICIA_CIVIL",
        link="/ocorrencias/1",
        metadados={"ocorrencia_id": "1"},
        instante=CRIADA_EM,
    )


def test_converte_notificacao_nao_lida() -> None:
    notificacao = _notificacao()

    assert para_notificacao_output(notificacao) == NotificacaoOutput(
        id=notificacao.id,
        usuario_id=USUARIO_ID,
        papel_destinatario="DELEGADO",
        departamento_destinatario="POLICIA_CIVIL",
        titulo="Nova Ocorrência",
        mensagem="Ocorrência registrada no plantão.",
        tipo="NOVA_OCORRENCIA",
        prioridade="ALTA",
        link="/ocorrencias/1",
        lida=False,
        lida_em=None,
        criada_em=CRIADA_EM.isoformat(),
    )


def test_converte_instante_de_leitura_em_iso() -> None:
    notificacao = _notificacao()
    notificacao.marcar_lida(LIDA_EM)

    saida = para_notificacao_output(notificacao)

    assert saida.lida is True
    assert saida.lida_em == LIDA_EM.isoformat()
