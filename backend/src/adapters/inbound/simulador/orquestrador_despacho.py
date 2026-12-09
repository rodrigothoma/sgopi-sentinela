"""
Orquestrador de despacho/encerramento automáticos (Issues #62/#63 — RF02/RF18/RF19/RNF04).

*Driving adapter* opt-in: a cada ciclo observa o banco e chama os MESMOS casos de
uso do Operador humano (``DespacharViatura``/``EncerrarOcorrencia``). Nenhuma
alteração em domain/, application/, ports/, migrações ou na máquina de estados.

Regras implementadas:
- Só despacha ocorrência ``VALIDADA`` esperando além de ``janela_carencia_segundos``
  (medido por ``atualizada_em`` == instante da validação), as mais graves primeiro
  (prioridade URGENTE → BAIXA, depois a mais antiga — sugestão #7);
- A viatura ``DISPONIVEL`` mais próxima é escolhida pelo serviço de proximidade do
  domínio (Haversine + ``posicao_valida``) — nunca recalcula distância aqui (RNF04);
- Viatura com GPS vencido (> ``max_idade_segundos``) nunca é despachada (RNF04);
- Teto de despachos simultâneos (tamanho da frota da demo) e unicidade por viatura;
- Só encerra após a viatura chegar (``OPERANDO``) + ``tempo_atendimento_segundos``;
  instante da chegada é mantido em memória (``Viatura`` não tem ``chegou_em``);
- Ocorrência com apoio manual (múltiplas ordens ativas, Issue #64) nunca é
  encerrada automaticamente — o operador encerra quando quiser liberar todas;
- Carência evita disputa com o despacho manual do painel (sem 409/422 espúrios).

Ligado/desligado junto com a telemetria via ``/v1/simulador``; desligado por padrão
e nunca ativo em testes automatizados.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID

from adapters.inbound.simulador.catalogo_demo import MARCA_SIMULADO
from adapters.inbound.simulador.tarefa_periodica import TarefaPeriodica
from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_despachar_viatura import (
    DespacharInput,
    EncerrarInput,
    InterfaceDespacharViatura,
    InterfaceEncerrarOcorrencia,
)
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_ocorrencia import (
    FiltroOcorrencias,
    RepositorioOcorrencia,
)
from application.ports.outbound.repositorio_ordem_despacho import RepositorioOrdemDespacho
from application.ports.outbound.repositorio_viatura import RepositorioViatura
from domain.despacho.servico_proximidade import sugerir_viaturas_proximas
from domain.ocorrencia.status import StatusOcorrencia
from domain.viatura.entity import SituacaoViatura

log = logging.getLogger("sgopi.orquestrador_despacho")

# Teto de despachos simultâneos com a frota do seed (5 viaturas). A capacidade real
# também é limitada pelas viaturas DISPONIVEL do tick.
TETO_DESPACHOS_SIMULTANEOS = 5
LIMITE_ORDENS_ATIVAS = 500
LIMITE_OCORRENCIAS = 100
OBSERVACOES_DESPACHO = "Despacho automático (simulação)"


@dataclass(frozen=True)
class ContextoDespacho:
    """Dependências do ciclo na mesma sessão, com atores opcionais enquanto o seed está ausente."""

    viaturas: RepositorioViatura
    ocorrencias: RepositorioOcorrencia
    ordens: RepositorioOrdemDespacho
    despachar: InterfaceDespacharViatura
    encerrar: InterfaceEncerrarOcorrencia
    ator_operador: Ator | None
    ator_delegado: Ator | None


class OrquestradorDespacho(TarefaPeriodica):
    """Tarefa periódica (``TarefaPeriodica``): encerra atendimentos vencidos e despacha validadas."""

    NOME: ClassVar[str] = "orquestrador-despacho"
    INTERVALO_MINIMO_SEGUNDOS: ClassVar[float] = 1.0

    def __init__(
        self,
        fabrica_contexto: Callable[[], AbstractAsyncContextManager[ContextoDespacho]],
        relogio: Relogio,
        intervalo_segundos: float = 5.0,
        janela_carencia_segundos: int = 20,
        tempo_atendimento_segundos: int = 45,
        max_idade_segundos: int = 60,
        teto_despachos: int = TETO_DESPACHOS_SIMULTANEOS,
    ) -> None:
        super().__init__(intervalo_segundos)
        self._fabrica = fabrica_contexto
        self._relogio = relogio
        self.janela_carencia = janela_carencia_segundos
        self.tempo_atendimento = tempo_atendimento_segundos
        self.max_idade = max_idade_segundos
        self.teto_despachos = teto_despachos
        # Instante da chegada ao local por viatura (em memória, como o cache de rotas).
        self._chegadas: dict[UUID, datetime] = {}
        self.ocioso = 0
        self.despachados = 0
        self.encerrados = 0

    def _status_especifico(self) -> dict[str, Any]:
        return {
            "janela_carencia_segundos": self.janela_carencia,
            "tempo_atendimento_segundos": self.tempo_atendimento,
            "ocioso": self.ocioso,
            "despachados": self.despachados,
            "encerrados": self.encerrados,
        }

    async def _pode_iniciar(self) -> bool:
        """Sem 'simulador-operador'/'simulador-delegado', loga 'rode o seed' e não inicia."""
        try:
            async with self._fabrica() as contexto:
                if contexto.ator_operador is None or contexto.ator_delegado is None:
                    log.warning("orquestrador: usuários 'simulador-operador'/'simulador-delegado' não encontrados — rode o seed; não iniciado")
                    return False
        except Exception:
            log.exception("orquestrador: falha ao verificar atores; não iniciado")
            return False
        return True

    def _apos_ciclo(self, acoes: int) -> None:
        if acoes == 0:
            self.ocioso += 1

    # ------------------------------------------------------------------ decisão

    def _desfecho(self, prefixo: str) -> str:
        return f"{MARCA_SIMULADO} Atendimento simulado concluído pela viatura {prefixo}."

    async def _ciclo(self) -> int:
        """Um ciclo de decisão; devolve encerramentos + despachos e nunca levanta (log e segue)."""
        agora = self._relogio.agora()
        try:
            async with self._fabrica() as contexto:
                ator_operador, ator_delegado = contexto.ator_operador, contexto.ator_delegado
                if ator_operador is None or ator_delegado is None:
                    log.warning("orquestrador: atores do seed ausentes — rode o seed")
                    return 0
                ativas = await contexto.ordens.listar(None, somente_ativas=True, limit=LIMITE_ORDENS_ATIVAS)
                encerrados = await self._processar_encerramentos(contexto.viaturas, contexto.encerrar, ator_delegado, ativas, agora)
                despachados = await self._processar_despachos(contexto.viaturas, contexto.ocorrencias, contexto.despachar, ator_operador, ativas, agora)
                return encerrados + despachados
        except Exception as exc:
            log.warning("orquestrador: ciclo falhou, tentando no próximo: %s", exc)
            return 0

    async def _processar_encerramentos(
        self,
        viaturas: RepositorioViatura,
        encerrar: InterfaceEncerrarOcorrencia,
        ator_delegado: Ator,
        ativas: list,
        agora: datetime,
    ) -> int:
        encerrados = 0
        ids_ativos = {ordem.viatura_id for ordem in ativas}
        for viatura_id in list(self._chegadas):
            if viatura_id not in ids_ativos:
                self._chegadas.pop(viatura_id, None)  # ordem encerrada manualmente: limpa rastro
        ordens_por_ocorrencia: dict[UUID, int] = {}
        for ordem in ativas:
            ordens_por_ocorrencia[ordem.ocorrencia_id] = ordens_por_ocorrencia.get(ordem.ocorrencia_id, 0) + 1
        for ordem in ativas:
            if ordens_por_ocorrencia[ordem.ocorrencia_id] != 1:
                continue  # apoio manual (Issue #64): encerramento é decisão do operador
            viatura = await viaturas.buscar_por_id(ordem.viatura_id)
            if viatura is None or viatura.situacao != SituacaoViatura.OPERANDO:
                continue
            chegada = self._chegadas.get(ordem.viatura_id)
            if chegada is None:
                self._chegadas[ordem.viatura_id] = agora  # chegada observada neste ciclo
                continue
            if (agora - chegada).total_seconds() < self.tempo_atendimento:
                continue
            try:
                await encerrar.executar(
                    ator_delegado,
                    EncerrarInput(ocorrencia_id=ordem.ocorrencia_id, desfecho=self._desfecho(viatura.prefixo)),
                )
                self.encerrados += 1
                encerrados += 1
                log.info("orquestrador encerrou ordem %s (ocorrência %s, viatura %s)", ordem.numero, ordem.ocorrencia_id, viatura.prefixo)
            except Exception as exc:
                log.warning("orquestrador: falha ao encerrar %s: %s", ordem.numero, exc)
            finally:
                self._chegadas.pop(ordem.viatura_id, None)
        return encerrados

    async def _processar_despachos(
        self,
        viaturas: RepositorioViatura,
        ocorrencias: RepositorioOcorrencia,
        despachar: InterfaceDespacharViatura,
        ator_operador: Ator,
        ativas: list,
        agora: datetime,
    ) -> int:
        capacidade = self.teto_despachos - len(ativas)
        if capacidade <= 0:
            return 0
        empenhadas = {ordem.ocorrencia_id for ordem in ativas}
        candidatas = [
            o for o in await ocorrencias.listar(
                FiltroOcorrencias(status=(StatusOcorrencia.VALIDADA,), limit=LIMITE_OCORRENCIAS, ordenar_por_prioridade=True)
            )
            if o.id not in empenhadas and (agora - o.atualizada_em).total_seconds() >= self.janela_carencia
        ][:capacidade]
        if not candidatas:
            return 0
        frota = [v for v in await viaturas.listar((SituacaoViatura.DISPONIVEL,))]
        usadas: set[UUID] = set()
        despachados = 0
        for o in candidatas:
            restantes = [v for v in frota if v.id not in usadas]
            sugeridas = sugerir_viaturas_proximas(o.coordenada, restantes, agora, self.max_idade, quantidade=1)
            if not sugeridas:
                if restantes:
                    log.info(
                        "orquestrador: %d viatura(s) DISPONIVEL sem GPS válido (RNF04) — despacho automático bloqueado para %s",
                        len(restantes),
                        o.numero_protocolo,
                    )
                continue
            viatura = sugeridas[0].viatura
            try:
                await despachar.executar(
                    ator_operador,
                    DespacharInput(ocorrencia_id=o.id, viatura_id=viatura.id, observacoes=OBSERVACOES_DESPACHO),
                )
                self.despachados += 1
                usadas.add(viatura.id)
                despachados += 1
                log.info("orquestrador despachou %s para a ocorrência %s", viatura.prefixo, o.numero_protocolo)
            except Exception as exc:
                log.warning("orquestrador: falha ao despachar para %s: %s", o.numero_protocolo, exc)
        return despachados
