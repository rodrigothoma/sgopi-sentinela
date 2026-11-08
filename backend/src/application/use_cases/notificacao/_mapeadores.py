"""Conversão Notificacao → NotificacaoOutput."""
from application.ports.inbound.interface_notificacoes import NotificacaoOutput
from domain.notificacao.entity import Notificacao


def para_notificacao_output(n: Notificacao) -> NotificacaoOutput:
    return NotificacaoOutput(
        id=n.id,
        usuario_id=n.usuario_id,
        papel_destinatario=n.papel_destinatario,
        departamento_destinatario=n.departamento_destinatario,
        titulo=n.titulo,
        mensagem=n.mensagem,
        tipo=n.tipo.value,
        prioridade=n.prioridade.value,
        link=n.link,
        lida=n.lida,
        lida_em=n.lida_em.isoformat() if n.lida_em else None,
        criada_em=n.criada_em.isoformat(),
    )
