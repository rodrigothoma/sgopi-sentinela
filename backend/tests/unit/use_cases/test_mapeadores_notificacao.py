"""Caracterização da conversão Notificacao → NotificacaoOutput (o formato que o sininho consome)."""
from datetime import UTC, datetime
from uuid import UUID

from application.ports.inbound.interface_notificacoes import NotificacaoOutput
from application.use_cases.notificacao._mapeadores import para_notificacao_output
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao

CRIADA = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)
LIDA = datetime(2026, 11, 8, 13, 30, tzinfo=UTC)
USUARIO = UUID("30000000-0000-0000-0000-000000000001")


def test_mapeia_todos_os_campos_com_enums_e_datas_como_texto() -> None:
    n = Notificacao.criar(
        titulo="Ocorrência validada", mensagem="Furto — despacho da autoridade", tipo=TipoNotificacao.REVISAO_OCORRENCIA,
        prioridade=PrioridadeNotificacao.BAIXA, usuario_id=USUARIO, link="/minhas", instante=CRIADA,
    )
    n.marcar_lida(LIDA)

    assert para_notificacao_output(n) == NotificacaoOutput(
        id=n.id, usuario_id=USUARIO, papel_destinatario=None, departamento_destinatario=None,
        titulo="Ocorrência validada", mensagem="Furto — despacho da autoridade", tipo="REVISAO_OCORRENCIA",
        prioridade="BAIXA", link="/minhas", lida=True, lida_em="2026-11-08T13:30:00+00:00",
        criada_em="2026-11-08T12:00:00+00:00",
    )


def test_notificacao_nao_lida_sem_data_de_leitura() -> None:
    n = Notificacao.criar(titulo="Aviso geral", mensagem="Mensagem do sistema", papel_destinatario="DELEGADO", instante=CRIADA)

    saida = para_notificacao_output(n)

    assert (saida.lida, saida.lida_em, saida.papel_destinatario, saida.tipo) == (False, None, "DELEGADO", "SISTEMA")
