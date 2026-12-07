"""Caso de uso: Conceder Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    ConcederMedidaInput,
    InterfaceConcederMedida,
    MedidaProtetivaOutput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial, TipoDocumentoSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoCriacaoAuditado
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.auditoria.evento import EventoAuditoria
from domain.medida_protetiva.auditoria import MedidaConcedida
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class ConcederMedida(ComandoCriacaoAuditado[MedidaProtetiva, ConcederMedidaInput, MedidaProtetivaOutput], InterfaceConcederMedida):
    """Template ``ComandoCriacaoAuditado``: ocorrência de origem, número e medida na mesma transação."""

    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        repositorio_ocorrencia: RepositorioOcorrencia,
        gerador_numero: GeradorNumeroSequencial,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repo_medida = repositorio_medida
        self._repo_ocorrencia = repositorio_ocorrencia
        self._gerador = gerador_numero

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_MEDIDAS, "Apenas o Delegado de Polícia pode formalizar concessão de medidas protetivas.", chave="medida.apenas_delegado")

    async def _criar(self, ator: Ator, dados: ConcederMedidaInput, agora: datetime) -> tuple[MedidaProtetiva, EventoAuditoria]:
        await obter_ou_falhar(
            self._repo_ocorrencia.buscar_por_id,
            dados.ocorrencia_id,
            "Ocorrência de origem não encontrada.",
            chave="ocorrencia.nao_encontrada",
            ocorrencia_id=str(dados.ocorrencia_id),
        )
        medida = MedidaProtetiva.conceder(
            numero_referencia=await self._gerador.proximo(TipoDocumentoSequencial.MEDIDA_PROTETIVA, agora.year),
            ocorrencia_id=dados.ocorrencia_id,
            delegado_id=ator.id,
            vitima_id=dados.vitima_id,
            agressor_id=dados.agressor_id,
            tipos_restricao=dados.tipos_restricao,
            data_inicio=dados.data_inicio or data_operacional(agora),
            prazo_dias=dados.prazo_dias,
            instante=agora,
            distancia_minima_metros=dados.distancia_minima_metros,
            condicoes_especificas=dados.condicoes_especificas,
        )
        return medida, MedidaConcedida.de(medida)

    async def _salvar(self, entidade: MedidaProtetiva) -> None:
        await self._repo_medida.salvar(entidade)

    async def _saida(self, entidade: MedidaProtetiva, ator: Ator, agora: datetime) -> MedidaProtetivaOutput:
        return para_medida_output(entidade, data_operacional(agora))
