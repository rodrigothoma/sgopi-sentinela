"""
Adapter de saída: EmailAlertaVencimentoMedida (RF09 / UC12).

Monta o e-mail oficial de vencimento de medida (assunto, HTML e texto) e o entrega pela porta
genérica de e-mail. Todo texto vindo do cadastro passa por ``html.escape``: nome com markup não
vira HTML no e-mail. Falha de envio é registrada e devolvida como False.
"""
from __future__ import annotations

import html
import logging

from application.ports.outbound.porta_email_alerta_vencimento import DadosAlertaVencimento, PortaEmailAlertaVencimento
from application.ports.outbound.porta_notificacao_email import PortaNotificacaoEmail

log = logging.getLogger("sgopi.medidas.alerta")

FORMATO_DATA = "%d/%m/%Y"


class EmailAlertaVencimentoMedida(PortaEmailAlertaVencimento):
    def __init__(self, email: PortaNotificacaoEmail) -> None:
        self._email = email

    async def enviar_alerta(self, para: str, dados: DadosAlertaVencimento) -> bool:
        assunto = f"[SGOPI Sentinela] Alerta Oficial: Vencimento de Medida Protetiva ({dados.numero_referencia})"
        try:
            return await self._email.enviar_email(
                para=para, assunto=assunto, corpo_html=_corpo_html(dados), corpo_texto=_corpo_texto(dados)
            )
        except Exception as e:
            log.warning("Falha ao enviar e-mail de vencimento de medida: %s", e)
            return False


def _corpo_texto(d: DadosAlertaVencimento) -> str:
    return (
        f"SGOPI Sentinela - Alerta Oficial\n"
        f"Medida Protetiva: {d.numero_referencia}\n"
        f"Vítima: {d.nome_vitima}\n"
        f"Agressor: {d.nome_agressor}\n"
        f"Data de Vencimento: {d.data_vencimento.strftime(FORMATO_DATA)} ({d.dias_restantes} dias restantes)\n"
        f"Restrições: {', '.join(d.tipos_restricao)}\n"
    )


def _corpo_html(d: DadosAlertaVencimento) -> str:
    esc = html.escape
    vencimento = d.data_vencimento.strftime(FORMATO_DATA)
    return f"""
            <div style="font-family: Arial, sans-serif; line-height: 1.6; color: #1e293b; max-width: 600px; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">
                <div style="background-color: #0f172a; padding: 20px; color: #ffffff;">
                    <h2 style="margin: 0; font-size: 20px;">SGOPI Sentinela — Segurança Pública</h2>
                    <p style="margin: 4px 0 0 0; color: #94a3b8; font-size: 13px;">Comunicação Oficial de Proteção à Vítima</p>
                </div>
                <div style="padding: 24px;">
                    <p>Prezada(o) <strong>{esc(d.nome_vitima)}</strong>,</p>
                    <p>Informamos que a Medida Protetiva de Urgência sob o número de referência <strong>{esc(d.numero_referencia)}</strong> atingiu a janela de acompanhamento de vigência.</p>
                    <div style="background-color: #fef2f2; border-left: 4px solid #ef4444; padding: 12px 16px; margin: 16px 0;">
                        <p style="margin: 0; font-weight: bold; color: #991b1b;">Situação do Prazo:</p>
                        <p style="margin: 4px 0 0 0; color: #b91c1c;">Vencimento previsto para: <strong>{vencimento}</strong> ({d.dias_restantes} dia(s) restante(s)).</p>
                    </div>
                    <p><strong>Agressor Vinculado:</strong> {esc(d.nome_agressor)}</p>
                    <p><strong>Restrições Aplicadas:</strong> {esc(', '.join(d.tipos_restricao))}</p>
                    <p style="font-size: 13px; color: #64748b; margin-top: 24px;">Caso haja necessidade de prorrogação ou suporte de segurança emergencial, procure imediatamente a Delegacia Especializada ou a autoridade policial competente.</p>
                </div>
                <div style="background-color: #f8fafc; padding: 12px 24px; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0;">
                    Mensagem automatizada gerada pelo SGOPI Sentinela conforme a Lei 11.340 e diretrizes institucionais.
                </div>
            </div>
            """
