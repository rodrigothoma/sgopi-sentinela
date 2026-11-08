"""
Casos de uso para Inteligência Criminal, Manchas Criminais e Alertas de Criticidade (RF05 / UC05 / UC11).
"""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import (
    InterfaceCalcularAreasRisco,
    InterfaceConfirmarCienciaAlerta,
    InterfaceEmitirAlertaCriticidade,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.repositorio_ocorrencia import FiltroOcorrencias, RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.inteligencia.manchas import (
    PARAMETROS_AREAS_RISCO_PADRAO,
    AreaRisco,
    ParametrosAreasRisco,
    PontoOcorrencia,
    identificar_areas_risco,
)
from domain.notificacao.entity import NivelCriticidadeAlerta, Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import EntidadeNaoEncontradaError


class CalcularAreasRiscoUseCase(InterfaceCalcularAreasRisco):
    """Lê as ocorrências recentes e delega o agrupamento ao serviço de manchas do domínio."""

    def __init__(
        self,
        repositorio_ocorrencia: RepositorioOcorrencia,
        relogio: Relogio,
        parametros: ParametrosAreasRisco = PARAMETROS_AREAS_RISCO_PADRAO,
    ) -> None:
        self._repo_ocorrencia = repositorio_ocorrencia
        self._relogio = relogio
        self._parametros = parametros

    async def executar(self, dias: int = 7) -> list[dict]:
        agora = self._relogio.agora()
        inicio_periodo = agora - timedelta(days=dias)
        recentes = await self._repo_ocorrencia.listar(
            FiltroOcorrencias(limit=self._parametros.limite_varredura, mais_recentes_primeiro=True)
        )
        pontos = [
            PontoOcorrencia(o.numero_protocolo, o.natureza, o.coordenada, o.criada_em)
            for o in recentes
            if o.coordenada is not None and o.criada_em >= inicio_periodo
        ]
        areas = [_para_dict(area) for area in identificar_areas_risco(pontos, agora, self._parametros)]
        return sorted(areas, key=lambda a: (a["total_24h"], a["total_ocorrencias"]), reverse=True)


def _para_dict(area: AreaRisco) -> dict:
    """Formato público consumido pelo mapa tático e pelo motor de conexões."""
    return {
        "id": f"area-risco-{area.grupo}",
        "nome": f"Zona Crítica {area.grupo} — {', '.join(area.naturezas_predominantes)}",
        "latitude": round(area.centro.latitude, 6),
        "longitude": round(area.centro.longitude, 6),
        "raio_metros": round(area.raio_metros, 1),
        "nivel_risco": area.nivel.value,
        "total_ocorrencias": area.total_ocorrencias,
        "total_24h": area.total_janela_curta,
        "naturezas_predominantes": list(area.naturezas_predominantes),
        "protocolos": list(area.protocolos),
    }


class EmitirAlertaCriticidadeUseCase(InterfaceEmitirAlertaCriticidade):
    def __init__(
        self,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        publicador_eventos: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho | None = None,
    ) -> None:
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._publicador = publicador_eventos
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, dados_alerta: dict) -> dict:
        agora = self._relogio.agora()
        titulo = dados_alerta.get("titulo") or "Alerta de Criticidade em Área de Risco"
        mensagem = dados_alerta.get("mensagem") or "Concentração crítica de ocorrências detectada na mancha criminal."
        papel_destinatario = dados_alerta.get("papel_destinatario") or None
        nivel = dados_alerta.get("nivel_criticidade", NivelCriticidadeAlerta.CRITICA.value)
        prioridade = PrioridadeNotificacao.CRITICA if nivel == NivelCriticidadeAlerta.CRITICA.value else PrioridadeNotificacao.ALTA

        notif = Notificacao.criar(
            titulo=titulo,
            mensagem=mensagem,
            tipo=TipoNotificacao.ALERTA_CRITICIDADE,
            prioridade=prioridade,
            papel_destinatario=papel_destinatario,
            link="/painel",
            metadados=dados_alerta,
            instante=agora,
        )

        if self._uow:
            async with self._uow:
                salva = await self._repo_notif.salvar(notif)
                await self._porta_auditoria.registrar(
                    RegistroAuditoria(
                        quem=ator.id,
                        quando=agora,
                        operacao=OperacaoAuditada.INTELIGENCIA_EMITIR_ALERTA,
                        entidade=EntidadeAuditada.INTELIGENCIA_CRIMINAL,
                        entidade_id=str(salva.id),
                        dados_depois=dados_alerta,
                    )
                )
                await self._uow.commit()
        else:
            salva = await self._repo_notif.salvar(notif)
            await self._porta_auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.INTELIGENCIA_EMITIR_ALERTA,
                    entidade=EntidadeAuditada.INTELIGENCIA_CRIMINAL,
                    entidade_id=str(salva.id),
                    dados_depois=dados_alerta,
                )
            )

        # UC11 / sq11: Disparo de evento via WebSocket
        await self._publicador.publicar(
            EventoDominio(
                tipo="ALERTA_CRITICIDADE",
                ocorrido_em=agora,
                dados={
                    "notificacao_id": str(salva.id),
                    "titulo": salva.titulo,
                    "mensagem": salva.mensagem,
                    "dados": dados_alerta,
                },
            )
        )

        return {
            "alerta_id": str(salva.id),
            "titulo": salva.titulo,
            "status": "EMITIDO",
            "criada_em": salva.criada_em.isoformat(),
        }


class ConfirmarCienciaAlertaUseCase(InterfaceConfirmarCienciaAlerta):
    def __init__(
        self,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        relogio: Relogio,
        uow: UnidadeDeTrabalho | None = None,
    ) -> None:
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, alerta_id: str) -> None:
        try:
            uid = UUID(alerta_id)
        except ValueError as exc:
            raise EntidadeNaoEncontradaError(f"ID de alerta inválido: {alerta_id}") from exc

        notif = await self._repo_notif.obter_por_id(uid)
        if notif is None:
            raise EntidadeNaoEncontradaError(f"Alerta {alerta_id} não encontrado.")

        agora = self._relogio.agora()
        notif.marcar_lida(agora)
        papel_str = ator.papel.value if hasattr(ator.papel, "value") else str(ator.papel)

        if self._uow:
            async with self._uow:
                await self._repo_notif.salvar(notif)
                await self._porta_auditoria.registrar(
                    RegistroAuditoria(
                        quem=ator.id,
                        quando=agora,
                        operacao=OperacaoAuditada.INTELIGENCIA_REGISTRAR_CIENCIA,
                        entidade=EntidadeAuditada.NOTIFICACAO,
                        entidade_id=str(uid),
                        dados_depois={"supervisor": ator.login, "papel": papel_str},
                    )
                )
                await self._uow.commit()
        else:
            await self._repo_notif.salvar(notif)
            await self._porta_auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.INTELIGENCIA_REGISTRAR_CIENCIA,
                    entidade=EntidadeAuditada.NOTIFICACAO,
                    entidade_id=str(uid),
                    dados_depois={"supervisor": ator.login, "papel": papel_str},
                )
            )
