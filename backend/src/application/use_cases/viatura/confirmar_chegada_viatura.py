"""
Caso de uso: ConfirmarChegadaViatura (RF02 · UC02, Cenário de Exceção I).

Complementa a chegada automática da telemetria (``RegistrarPosicaoViatura``): sem GPS
confiável, o Operador confirma pelo rádio que a viatura chegou e ela passa de
EM_DESLOCAMENTO a OPERANDO pela mesma regra do domínio (``Viatura.chegar_ao_local``).

A auditoria reaproveita ``viatura.chegada_ao_local`` com ``origem = manual`` e o ator
no contexto; o evento de tempo real é o mesmo da chegada automática e só sai depois
do commit. Chegada já registrada (por GPS ou manualmente) é recusada sem efeito.
"""
from __future__ import annotations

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
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.viatura._comum import carregar_viatura
from application.use_cases.viatura._mapeadores import para_output
from domain.despacho.entity import OrdemDeDespacho
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import ConflitoError
from domain.usuario.permissoes import Permissao
from domain.viatura.auditoria import ORIGEM_CHEGADA_MANUAL, ViaturaChegouAoLocal
from domain.viatura.entity import Viatura
from domain.viatura.eventos import viatura_chegou_ao_local


class ConfirmarChegadaViatura(InterfaceConfirmarChegadaViatura):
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
        self._viaturas, self._ordens, self._ocorrencias = viaturas, ordens, ocorrencias
        self._uow, self._relogio, self._auditoria, self._publicador, self._max_idade = uow, relogio, auditoria, publicador, max_idade

    async def executar(self, ator: Ator, input_dto: ConfirmarChegadaInput) -> ViaturaOutput:
        ator.exigir(Permissao.DESPACHAR_VIATURA)
        agora = self._relogio.agora()
        async with self._uow:
            viatura = await carregar_viatura(self._viaturas, input_dto.viatura_id)
            viatura.chegar_ao_local(agora)
            evento = await self._registrar_chegada(ator, viatura, agora)
            await self._viaturas.salvar(viatura)
            await self._uow.commit()
        await self._publicador.publicar(evento)
        return para_output(viatura, agora, self._max_idade)

    async def _registrar_chegada(self, ator: Ator, viatura: Viatura, agora: datetime) -> EventoDominio:
        """Audita a chegada manual na ordem ativa e monta o evento de tempo real (publicado após o commit)."""
        ordem = await self._ordem_ativa(viatura)
        ocorrencia = await obter_ou_falhar(
            self._ocorrencias.buscar_por_id, ordem.ocorrencia_id, "Ocorrência não encontrada.", chave="ocorrencia.not_found"
        )
        await self._auditoria.registrar(
            ViaturaChegouAoLocal.de(
                viatura, ocorrencia_id=ocorrencia.id, numero_ordem=ordem.numero, distancia_metros=None, origem=ORIGEM_CHEGADA_MANUAL
            ),
            ator.contexto_auditoria(agora),
        )
        return viatura_chegou_ao_local(
            viatura, agora,
            ocorrencia_id=str(ocorrencia.id), numero_protocolo=ocorrencia.numero_protocolo, numero_ordem=ordem.numero,
            distancia_metros=None, origem=ORIGEM_CHEGADA_MANUAL,
        )

    async def _ordem_ativa(self, viatura: Viatura) -> OrdemDeDespacho:
        ordem = await self._ordens.buscar_ativa_por_viatura(viatura.id)
        if ordem is None:
            raise ConflitoError(f"Viatura {viatura.prefixo} sem ordem de despacho ativa.", chave="viatura.sem_ordem_ativa")
        return ordem
