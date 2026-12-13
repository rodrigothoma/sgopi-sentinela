"""
Casos de uso para Inteligência Criminal, Manchas Criminais e Alertas de Criticidade (RF05 / UC05 / UC11).
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import (
    AlertaCriticidadeInput,
    AlertaCriticidadeOutput,
    AreaRiscoOutput,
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
from domain.notificacao.auditoria import AlertaCriticidadeEmitido, CienciaAlertaRegistrada
from domain.notificacao.entity import NivelCriticidadeAlerta, Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.shared.geo import Coordenada, calcular_distancia_km

METROS_POR_KM = 1000.0

CHAVE_ALERTA_NAO_ENCONTRADO = "inteligencia.alerta_nao_encontrado"
STATUS_ALERTA_EMITIDO = "EMITIDO"


def calcular_distancia_metros(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância geodésica em metros, pelo mesmo Haversine de ``domain.shared.geo``."""
    return calcular_distancia_km(Coordenada(lat1, lon1), Coordenada(lat2, lon2)) * METROS_POR_KM


class CalcularAreasRisco(InterfaceCalcularAreasRisco):
    def __init__(self, repositorio_ocorrencia: RepositorioOcorrencia, relogio: Relogio) -> None:
        self._repo_ocorrencia = repositorio_ocorrencia
        self._relogio = relogio

    async def executar(self, dias: int = 7) -> list[AreaRiscoOutput]:
        agora = self._relogio.agora()
        limite_dias = agora - timedelta(days=dias)
        limite_24h = agora - timedelta(hours=24)

        todas = await self._repo_ocorrencia.listar(FiltroOcorrencias(limit=500, mais_recentes_primeiro=True))

        # Filtra ocorrências com coordenadas válidas dentro do período
        validas = [
            o for o in todas
            if o.coordenada is not None
            and o.criada_em >= limite_dias
        ]

        if not validas:
            return []

        # Agrupamento por proximidade (raio de até 1200 metros)
        clusters: list[list] = []
        visitados: set[str] = set()

        for oc in validas:
            oc_id_str = str(oc.id)
            if oc_id_str in visitados:
                continue

            lat1 = oc.coordenada.latitude
            lon1 = oc.coordenada.longitude
            cluster_atual = [oc]
            visitados.add(oc_id_str)

            for vizinha in validas:
                viz_id_str = str(vizinha.id)
                if viz_id_str in visitados:
                    continue
                lat2 = vizinha.coordenada.latitude
                lon2 = vizinha.coordenada.longitude
                dist = calcular_distancia_metros(lat1, lon1, lat2, lon2)
                if dist <= 1200.0:
                    cluster_atual.append(vizinha)
                    visitados.add(viz_id_str)

            clusters.append(cluster_atual)

        # Monta áreas de risco identificadas
        areas_risco: list[AreaRiscoOutput] = []
        for idx, cluster in enumerate(clusters, start=1):
            total_total = len(cluster)
            ocorrencias_24h = [o for o in cluster if o.criada_em >= limite_24h]
            total_24h = len(ocorrencias_24h)

            # Considera área de risco se houver >= 2 ocorrências em 24h OU >= 3 no período de 7 dias
            if total_24h >= 2 or total_total >= 3:
                lats = [o.coordenada.latitude for o in cluster]
                lons = [o.coordenada.longitude for o in cluster]
                centro_lat = sum(lats) / len(lats)
                centro_lon = sum(lons) / len(lons)

                # Raio dinâmico
                max_dist = max(calcular_distancia_metros(centro_lat, centro_lon, la, lo) for la, lo in zip(lats, lons, strict=True))
                raio = max(350.0, min(1500.0, max_dist + 150.0))

                # Naturezas predominantes
                naturezas_contagem: dict[str, int] = {}
                for o in cluster:
                    nat = o.natureza or "Diversos"
                    naturezas_contagem[nat] = naturezas_contagem.get(nat, 0) + 1
                principais_naturezas = sorted(naturezas_contagem.keys(), key=lambda k: naturezas_contagem[k], reverse=True)[:3]

                nivel = "CRITICA" if total_24h >= 3 else "ALTA"

                areas_risco.append(AreaRiscoOutput(
                    id=f"area-risco-{idx}",
                    nome=f"Zona Crítica {idx} — {', '.join(principais_naturezas)}",
                    latitude=round(centro_lat, 6),
                    longitude=round(centro_lon, 6),
                    raio_metros=round(raio, 1),
                    nivel_risco=nivel,
                    total_ocorrencias=total_total,
                    total_24h=total_24h,
                    naturezas_predominantes=principais_naturezas,
                    protocolos=[o.numero_protocolo for o in cluster],
                ))

        return sorted(areas_risco, key=lambda a: (a.total_24h, a.total_ocorrencias), reverse=True)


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

    async def executar(self, ator: Ator, dados_alerta: AlertaCriticidadeInput) -> AlertaCriticidadeOutput:
        agora = self._relogio.agora()
        critica = dados_alerta.nivel_criticidade == NivelCriticidadeAlerta.CRITICA.value
        metadados = asdict(dados_alerta)

        notif = Notificacao.criar(
            titulo=dados_alerta.titulo,
            mensagem=dados_alerta.mensagem,
            tipo=TipoNotificacao.ALERTA_CRITICIDADE,
            prioridade=PrioridadeNotificacao.CRITICA if critica else PrioridadeNotificacao.ALTA,
            papel_destinatario=dados_alerta.papel_destinatario,
            link="/painel",
            metadados=metadados,
            instante=agora,
        )

        async with self._uow:
            salva = await self._repo_notif.salvar(notif)
            evento = AlertaCriticidadeEmitido(notificacao_id=salva.id, dados_alerta=metadados)
            await self._porta_auditoria.registrar(evento, ator.contexto_auditoria(agora))
            await self._uow.commit()

        # UC11 / sq11: Disparo de evento via WebSocket
        await self._publicador.publicar(
            EventoDominio(
                tipo="ALERTA_CRITICIDADE",
                ocorrido_em=agora,
                dados={
                    "notificacao_id": str(salva.id),
                    "titulo": salva.titulo,
                    "mensagem": salva.mensagem,
                    "dados": metadados,
                },
            )
        )

        return AlertaCriticidadeOutput(
            alerta_id=salva.id,
            titulo=salva.titulo,
            status=STATUS_ALERTA_EMITIDO,
            criada_em=salva.criada_em.isoformat(),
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
        try:
            uid = UUID(alerta_id)
        except ValueError as exc:
            raise EntidadeNaoEncontradaError(f"ID de alerta inválido: {alerta_id}", chave=CHAVE_ALERTA_NAO_ENCONTRADO) from exc

        notif = await self._repo_notif.obter_por_id(uid)
        # Só alerta de criticidade destinado ao ator; o resto é 404 para não revelar que o id existe (S-01).
        if (
            notif is None
            or notif.tipo != TipoNotificacao.ALERTA_CRITICIDADE
            or not notif.destinada_a(ator.id, ator.papel.value)
        ):
            raise EntidadeNaoEncontradaError(f"Alerta {alerta_id} não encontrado.", chave=CHAVE_ALERTA_NAO_ENCONTRADO)

        agora = self._relogio.agora()
        notif.marcar_lida(agora)
        evento = CienciaAlertaRegistrada(notificacao_id=uid, supervisor=ator.login, papel=ator.papel.value)

        async with self._uow:
            await self._repo_notif.salvar(notif)
            await self._porta_auditoria.registrar(evento, ator.contexto_auditoria(agora))
            await self._uow.commit()
