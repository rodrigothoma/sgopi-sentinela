"""
Caso de uso: Emitir Alerta de Vencimento de Medida Protetiva (RF09 / UC12).

Dispara alertas em lote (automático para medidas com vencimento em <= 72h) ou manual para uma
medida específica: e-mail oficial à vítima (porta própria, o texto mora no adaptador), notificação
interna ao Delegado, auditoria imutável (RNF03) e carimbo na medida, estes três na mesma transação.
O evento de tempo real só sai depois do commit.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_alertas_vencimento_medida import (
    MODO_LOTE,
    MODO_MANUAL,
    AlertaVencimentoOutput,
    InterfaceEmitirAlertaVencimentoMedida,
    ResultadoAlertaVencimentoOutput,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.porta_email_alerta_vencimento import DadosAlertaVencimento, PortaEmailAlertaVencimento
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.medida_protetiva.entity import ESTADOS_VIGENTES, MedidaProtetiva, StatusMedida
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import ValorInvalidoError
from domain.shared.tempo import data_operacional
from domain.usuario.entity import Papel

# Teto de medidas vigentes lidas por varredura automática do alerta de vencimento (UC12).
LIMITE_VARREDURA = 500
NOME_VITIMA_PADRAO = "Vítima Protegida"
NOME_AGRESSOR_PADRAO = "Indivíduo Notificado"
EVENTO_ALERTA_VENCIMENTO = "MEDIDA_VENCIMENTO_ALERTA"
ROTA_MEDIDAS = "/medidas"


class EmitirAlertaVencimentoMedida(InterfaceEmitirAlertaVencimentoMedida):
    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        repositorio_ocorrencia: RepositorioOcorrencia,
        repositorio_notificacao: RepositorioNotificacao,
        porta_email_alerta: PortaEmailAlertaVencimento,
        porta_auditoria: PortaAuditoria,
        publicador_eventos: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo_medida = repositorio_medida
        self._repo_ocorrencia = repositorio_ocorrencia
        self._repo_notif = repositorio_notificacao
        self._email = porta_email_alerta
        self._porta_auditoria = porta_auditoria
        self._publicador = publicador_eventos
        self._relogio = relogio
        self._uow = uow

    async def executar(
        self,
        ator: Ator,
        medida_id: UUID | None = None,
        email_destinatario_customizado: str | None = None,
    ) -> ResultadoAlertaVencimentoOutput:
        agora = self._relogio.agora()
        if medida_id is not None:
            return await self._alertar_uma(ator, medida_id, email_destinatario_customizado, agora)
        return await self._varrer_vigentes(ator, agora)

    async def _alertar_uma(
        self, ator: Ator, medida_id: UUID, email_customizado: str | None, agora: datetime
    ) -> ResultadoAlertaVencimentoOutput:
        medida = await obter_ou_falhar(
            self._repo_medida.buscar_por_id, medida_id, f"Medida protetiva {medida_id} não encontrada.",
            chave="medida.nao_encontrada", medida_id=str(medida_id),
        )
        detalhe = await self._alertar(medida, ator, agora, email_customizado, manual=True)
        return _resultado(MODO_MANUAL, total=1, detalhes=[detalhe])

    async def _varrer_vigentes(self, ator: Ator, agora: datetime) -> ResultadoAlertaVencimentoOutput:
        hoje = data_operacional(agora)
        vigentes, _ = await self._repo_medida.listar(
            status=[s for s in StatusMedida if s in ESTADOS_VIGENTES], limit=LIMITE_VARREDURA
        )
        detalhes = [
            await self._alertar(m, ator, agora, None, manual=False) for m in vigentes if m.precisa_alerta(hoje, agora)
        ]
        return _resultado(MODO_LOTE, total=len(vigentes), detalhes=detalhes)

    async def _alertar(
        self, medida: MedidaProtetiva, ator: Ator, agora: datetime, email_customizado: str | None, *, manual: bool
    ) -> AlertaVencimentoOutput:
        dias_restantes = medida.dias_restantes(data_operacional(agora))
        ocorrencia = await self._repo_ocorrencia.buscar_por_id(medida.ocorrencia_id)
        dados, email_vitima = _dados_do_email(medida, ocorrencia, dias_restantes)
        destinatario = _destinatario(email_customizado, email_vitima, ocorrencia)
        enviado = bool(destinatario) and await self._email.enviar_alerta(destinatario, dados)
        medida.marcar_alerta_vencimento_enviado(agora)
        async with self._uow:
            await self._repo_notif.salvar(_notificacao(medida, dados, agora))
            await self._porta_auditoria.registrar(_auditoria(ator, medida, dias_restantes, destinatario, enviado, manual, agora))
            await self._repo_medida.salvar(medida)
            await self._uow.commit()
        await self._publicador.publicar(_evento(medida, dias_restantes, enviado, agora))
        return AlertaVencimentoOutput(
            medida_id=str(medida.id), numero_referencia=medida.numero_referencia, dias_restantes=dias_restantes,
            destinatario_email=destinatario, email_enviado=enviado, notificacao_gerada=True,
        )


def _resultado(modo: str, *, total: int, detalhes: list[AlertaVencimentoOutput]) -> ResultadoAlertaVencimentoOutput:
    enviados = sum(1 for d in detalhes if d.email_enviado or d.notificacao_gerada)
    return ResultadoAlertaVencimentoOutput(
        sucesso=True, modo=modo, total_processadas=total, alertas_enviados=enviados, detalhes=detalhes
    )


def _dados_do_email(
    medida: MedidaProtetiva, ocorrencia: Ocorrencia | None, dias_restantes: int
) -> tuple[DadosAlertaVencimento, str | None]:
    """Nomes da vítima e do agressor vêm dos envolvidos da ocorrência; sem cadastro, ficam os genéricos."""
    envolvidos = {e.id: e for e in (ocorrencia.envolvidos if ocorrencia else [])}
    vitima, agressor = envolvidos.get(medida.vitima_id), envolvidos.get(medida.agressor_id)
    dados = DadosAlertaVencimento(
        numero_referencia=medida.numero_referencia,
        nome_vitima=vitima.nome if vitima else NOME_VITIMA_PADRAO,
        nome_agressor=agressor.nome if agressor else NOME_AGRESSOR_PADRAO,
        data_vencimento=medida.data_vencimento,
        dias_restantes=dias_restantes,
        tipos_restricao=list(medida.tipos_restricao),
    )
    return dados, vitima.email if vitima else None


def _notificacao(medida: MedidaProtetiva, dados: DadosAlertaVencimento, agora: datetime) -> Notificacao:
    """Aviso interno ao Delegado da medida e ao papel de Delegado; CRÍTICA quando já venceu."""
    return Notificacao.criar(
        titulo=f"Vencimento de Medida: {medida.numero_referencia}",
        mensagem=(
            f"A medida {medida.numero_referencia} (Vítima: {dados.nome_vitima}) vence em {dados.dias_restantes} dia(s) "
            f"({medida.data_vencimento.strftime('%d/%m/%Y')})."
        ),
        tipo=TipoNotificacao.VENCIMENTO_MEDIDA,
        prioridade=PrioridadeNotificacao.ALTA if dados.dias_restantes > 0 else PrioridadeNotificacao.CRITICA,
        usuario_id=medida.delegado_id,
        papel_destinatario=Papel.DELEGADO.value,
        link=ROTA_MEDIDAS,
        metadados={
            "medida_id": str(medida.id),
            "numero_referencia": medida.numero_referencia,
            "dias_restantes": dados.dias_restantes,
            "data_vencimento": medida.data_vencimento.isoformat(),
        },
        instante=agora,
    )


def _auditoria(
    ator: Ator, medida: MedidaProtetiva, dias: int, destinatario: str, enviado: bool, manual: bool, agora: datetime
) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.MEDIDA_PROTETIVA_ALERTAR_VENCIMENTO,
        entidade=EntidadeAuditada.MEDIDA_PROTETIVA,
        entidade_id=str(medida.id),
        dados_depois={
            "numero_referencia": medida.numero_referencia,
            "dias_restantes": dias,
            "email_destinatario": destinatario,
            "email_enviado": enviado,
            "manual": manual,
        },
        ip=ator.ip,
    )


def _evento(medida: MedidaProtetiva, dias: int, enviado: bool, agora: datetime) -> EventoDominio:
    return EventoDominio(
        tipo=EVENTO_ALERTA_VENCIMENTO,
        ocorrido_em=agora,
        dados={
            "medida_id": str(medida.id),
            "numero_referencia": medida.numero_referencia,
            "dias_restantes": dias,
            "vencimento": medida.data_vencimento.isoformat(),
            "email_enviado": enviado,
        },
    )


def _destinatario(email_customizado: str | None, email_vitima: str | None, ocorrencia: Ocorrencia | None) -> str:
    """O e-mail oficial só vai para contato cadastrado na ocorrência (não serve de relay para terceiros)."""
    cadastrados = {(e.email or "").strip().lower() for e in (ocorrencia.envolvidos if ocorrencia else []) if e.email}
    if email_customizado and email_customizado.strip():
        escolhido = email_customizado.strip()
        if escolhido.lower() not in cadastrados:
            raise ValorInvalidoError(
                "O destinatário precisa ser um e-mail cadastrado para um envolvido da ocorrência.",
                chave="medida.destinatario_nao_cadastrado",
            )
        return escolhido
    vitima = (email_vitima or "").strip()
    return vitima if "@" in vitima else ""
