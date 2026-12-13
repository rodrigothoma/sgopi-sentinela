"""
Caso de uso: ConfirmarChegadaViatura (RF02 · UC02, Cenário de Exceção I).

Complementa a chegada automática da telemetria (``RegistrarPosicaoViatura``): sem GPS
confiável, o Operador confirma pelo rádio que a viatura chegou e ela passa de
EM_DESLOCAMENTO a OPERANDO pela mesma regra do domínio (``Viatura.chegar_ao_local``).

Segue o Template Method ``ComandoAuditado`` com um alvo de vários agregados: ``_carregar``
lê a viatura, a ordem ativa e a ocorrência e valida todas as pré-condições **antes** de
qualquer mutação; ``_aplicar`` só muda a viatura. A auditoria reaproveita
``viatura.chegada_ao_local`` com ``origem = manual`` e o ator no contexto; o evento de
tempo real é o mesmo da chegada automática e só sai depois do commit. Chegada já
registrada (por GPS ou manualmente) é recusada sem efeito.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_viaturas import ConfirmarChegadaInput, InterfaceConfirmarChegadaViatura, ViaturaOutput
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.repositorio_ordem_despacho import RepositorioOrdemDespacho
from application.ports.outbound.repositorio_viatura import RepositorioViatura
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.viatura._comum import carregar_viatura
from application.use_cases.viatura._mapeadores import para_output
from domain.auditoria.evento import EventoAuditoria
from domain.despacho.entity import OrdemDeDespacho
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import ConflitoError
from domain.usuario.permissoes import Permissao
from domain.viatura.auditoria import ORIGEM_CHEGADA_MANUAL, ViaturaChegouAoLocal
from domain.viatura.entity import Viatura
from domain.viatura.eventos import viatura_chegou_ao_local


@dataclass(frozen=True)
class AlvoChegada:
    """Agregados lidos juntos: só a viatura é alterada; ordem e ocorrência dão o contexto da chegada."""

    viatura: Viatura
    ordem: OrdemDeDespacho
    ocorrencia: Ocorrencia


class ConfirmarChegadaViatura(ComandoAuditado[AlvoChegada, ConfirmarChegadaInput, ViaturaOutput], InterfaceConfirmarChegadaViatura):
    def __init__(
        self,
        viaturas: RepositorioViatura,
        ordens: RepositorioOrdemDespacho,
        ocorrencias: RepositorioOcorrencia,
        uow: UnidadeDeTrabalho,
        relogio: Relogio,
        auditoria: PortaAuditoria,
        publicador: PublicadorEventos,
        max_idade: int,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria, publicador=publicador)
        self._viaturas = viaturas
        self._ordens = ordens
        self._ocorrencias = ocorrencias
        self._max_idade = max_idade

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.DESPACHAR_VIATURA)

    async def _carregar(self, ator: Ator, dados: ConfirmarChegadaInput) -> AlvoChegada:
        """Valida a chegada e a ordem ativa antes de mutar (a ordem dos erros é a do domínio)."""
        viatura = await carregar_viatura(self._viaturas, dados.viatura_id)
        viatura.exigir_chegada_possivel()
        ordem = await self._ordem_ativa(viatura)
        ocorrencia = await obter_ou_falhar(
            self._ocorrencias.buscar_por_id, ordem.ocorrencia_id, "Ocorrência não encontrada.", chave="ocorrencia.not_found"
        )
        return AlvoChegada(viatura, ordem, ocorrencia)

    async def _aplicar(self, entidade: AlvoChegada, ator: Ator, dados: ConfirmarChegadaInput, agora: datetime) -> EventoAuditoria:
        entidade.viatura.chegar_ao_local(agora)
        return ViaturaChegouAoLocal.de(
            entidade.viatura,
            ocorrencia_id=entidade.ocorrencia.id,
            numero_ordem=entidade.ordem.numero,
            distancia_metros=None,
            origem=ORIGEM_CHEGADA_MANUAL,
        )

    async def _salvar(self, entidade: AlvoChegada) -> None:
        await self._viaturas.salvar(entidade.viatura)

    async def _efeitos_na_transacao(self, entidade: AlvoChegada, agora: datetime) -> Sequence[EventoDominio]:
        """Evento de tempo real montado na transação e publicado pelo template após o commit."""
        return (
            viatura_chegou_ao_local(
                entidade.viatura,
                agora,
                ocorrencia_id=str(entidade.ocorrencia.id),
                numero_protocolo=entidade.ocorrencia.numero_protocolo,
                numero_ordem=entidade.ordem.numero,
                distancia_metros=None,
                origem=ORIGEM_CHEGADA_MANUAL,
            ),
        )

    async def _saida(self, entidade: AlvoChegada, ator: Ator, agora: datetime) -> ViaturaOutput:
        return para_output(entidade.viatura, agora, self._max_idade)

    async def _ordem_ativa(self, viatura: Viatura) -> OrdemDeDespacho:
        ordem = await self._ordens.buscar_ativa_por_viatura(viatura.id)
        if ordem is None:
            raise ConflitoError(f"Viatura {viatura.prefixo} sem ordem de despacho ativa.", chave="viatura.sem_ordem_ativa")
        return ordem
