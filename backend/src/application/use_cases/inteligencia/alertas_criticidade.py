"""Alertas de criticidade sobre manchas criminais (RF05 / UC11 / sq11): emitir e dar ciência."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import (
    AlertaCriticidadeInput,
    AlertaCriticidadeOutput,
    InterfaceConfirmarCienciaAlerta,
    InterfaceEmitirAlertaCriticidade,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.notificacao.entity import NivelCriticidadeAlerta, Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import EntidadeNaoEncontradaError

EVENTO_ALERTA_CRITICIDADE = "ALERTA_CRITICIDADE"
STATUS_EMITIDO = "EMITIDO"
ROTA_PAINEL_TATICO = "/painel"


class EmitirAlertaCriticidade(InterfaceEmitirAlertaCriticidade):
    def __init__(
        self,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        publicador_eventos: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._publicador = publicador_eventos
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, input_dto: AlertaCriticidadeInput) -> AlertaCriticidadeOutput:
        agora = self._relogio.agora()
        dados = asdict(input_dto)
        async with self._uow:
            alerta = await self._repo_notif.salvar(_notificacao(input_dto, dados, agora))
            await self._porta_auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.INTELIGENCIA_EMITIR_ALERTA,
                    entidade=EntidadeAuditada.INTELIGENCIA_CRIMINAL,
                    entidade_id=str(alerta.id),
                    dados_depois=dados,
                    ip=ator.ip,
                )
            )
            await self._uow.commit()
        await self._publicador.publicar(_evento(alerta, dados, agora))
        return AlertaCriticidadeOutput(
            alerta_id=str(alerta.id), titulo=alerta.titulo, status=STATUS_EMITIDO, criada_em=alerta.criada_em.isoformat()
        )


def _notificacao(entrada: AlertaCriticidadeInput, dados: dict[str, object], agora: datetime) -> Notificacao:
    critica = entrada.nivel_criticidade == NivelCriticidadeAlerta.CRITICA.value
    return Notificacao.criar(
        titulo=entrada.titulo,
        mensagem=entrada.mensagem,
        tipo=TipoNotificacao.ALERTA_CRITICIDADE,
        prioridade=PrioridadeNotificacao.CRITICA if critica else PrioridadeNotificacao.ALTA,
        papel_destinatario=entrada.papel_destinatario,
        link=ROTA_PAINEL_TATICO,
        metadados=dados,
        instante=agora,
    )


def _evento(alerta: Notificacao, dados: dict[str, object], agora: datetime) -> EventoDominio:
    """UC11 / sq11: difusão em tempo real pelo WebSocket."""
    return EventoDominio(
        tipo=EVENTO_ALERTA_CRITICIDADE,
        ocorrido_em=agora,
        dados={"notificacao_id": str(alerta.id), "titulo": alerta.titulo, "mensagem": alerta.mensagem, "dados": dados},
    )


class ConfirmarCienciaAlerta(InterfaceConfirmarCienciaAlerta):
    def __init__(
        self,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, alerta_id: str) -> None:
        alerta = await self._carregar(alerta_id)
        agora = self._relogio.agora()
        alerta.marcar_lida(agora)
        async with self._uow:
            await self._repo_notif.salvar(alerta)
            await self._porta_auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.INTELIGENCIA_REGISTRAR_CIENCIA,
                    entidade=EntidadeAuditada.NOTIFICACAO,
                    entidade_id=str(alerta.id),
                    dados_depois={"supervisor": ator.login, "papel": ator.papel.value},
                    ip=ator.ip,
                )
            )
            await self._uow.commit()

    async def _carregar(self, alerta_id: str) -> Notificacao:
        """Id malformado e alerta inexistente respondem igual: 404 com a mesma chave."""
        try:
            alerta = await self._repo_notif.buscar_por_id(UUID(alerta_id))
        except ValueError:
            alerta = None
        if alerta is None:
            raise EntidadeNaoEncontradaError(
                f"Alerta {alerta_id} não encontrado.", chave="inteligencia.alerta_nao_encontrado", alerta_id=alerta_id
            )
        return alerta
