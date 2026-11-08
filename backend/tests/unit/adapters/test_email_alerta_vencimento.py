"""E-mail oficial de vencimento de medida: composição, escape do cadastro e falha de envio."""
from datetime import date

from adapters.outbound.email.email_alerta_vencimento import EmailAlertaVencimentoMedida
from application.ports.outbound.porta_email_alerta_vencimento import DadosAlertaVencimento
from application.ports.outbound.porta_notificacao_email import PortaNotificacaoEmail

DADOS = DadosAlertaVencimento(
    numero_referencia="MP-2026-000001",
    nome_vitima="Maria da Silva",
    nome_agressor="João Infrator",
    data_vencimento=date(2026, 11, 10),
    dias_restantes=2,
    tipos_restricao=["AFASTAMENTO_DO_LAR"],
)


class EmailFake(PortaNotificacaoEmail):
    def __init__(self, falhar: bool = False) -> None:
        self.falhar, self.enviados = falhar, []

    async def enviar_email(self, para: str, assunto: str, corpo_html: str, corpo_texto: str) -> bool:
        if self.falhar:
            raise ConnectionError("SMTP fora do ar")
        self.enviados.append({"para": para, "assunto": assunto, "html": corpo_html, "texto": corpo_texto})
        return True


async def test_compoe_assunto_texto_e_html_com_os_dados_da_medida() -> None:
    email = EmailFake()

    assert await EmailAlertaVencimentoMedida(email).enviar_alerta("maria@exemplo.com", DADOS) is True

    [enviado] = email.enviados
    assert enviado["para"] == "maria@exemplo.com"
    assert enviado["assunto"] == "[SGOPI Sentinela] Alerta Oficial: Vencimento de Medida Protetiva (MP-2026-000001)"
    assert "Data de Vencimento: 10/11/2026 (2 dias restantes)" in enviado["texto"]
    assert "Restrições: AFASTAMENTO_DO_LAR" in enviado["texto"]
    assert "<strong>Maria da Silva</strong>" in enviado["html"] and "<strong>10/11/2026</strong>" in enviado["html"]


async def test_html_escapa_dados_do_cadastro() -> None:
    email = EmailFake()
    malicioso = DadosAlertaVencimento(
        numero_referencia="MP-1", nome_vitima='<img src=x onerror="alert(1)">', nome_agressor="<script>",
        data_vencimento=date(2026, 10, 10), dias_restantes=2, tipos_restricao=["<b>x</b>"],
    )

    await EmailAlertaVencimentoMedida(email).enviar_alerta("v@exemplo.com", malicioso)

    corpo = email.enviados[0]["html"]
    assert "<img" not in corpo and "<script>" not in corpo and "&lt;img" in corpo


async def test_falha_no_envio_devolve_false_sem_propagar() -> None:
    assert await EmailAlertaVencimentoMedida(EmailFake(falhar=True)).enviar_alerta("v@exemplo.com", DADOS) is False
