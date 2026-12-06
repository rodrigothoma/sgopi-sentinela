"""Conversão de notificação para o DTO de saída das portas de entrada."""
from __future__ import annotations

from application.ports.inbound.interface_notificacoes import NotificacaoOutput
from domain.notificacao.entity import Notificacao


def para_notificacao_output(notificacao: Notificacao) -> NotificacaoOutput:
    return NotificacaoOutput(
        id=notificacao.id,
        usuario_id=notificacao.usuario_id,
        papel_destinatario=notificacao.papel_destinatario,
        departamento_destinatario=notificacao.departamento_destinatario,
        titulo=notificacao.titulo,
        mensagem=notificacao.mensagem,
        tipo=notificacao.tipo.value,
        prioridade=notificacao.prioridade.value,
        link=notificacao.link,
        lida=notificacao.lida,
        lida_em=notificacao.lida_em.isoformat() if notificacao.lida_em else None,
        criada_em=notificacao.criada_em.isoformat(),
    )
