"""Base dos comandos que alteram uma medida protetiva existente (renovar e revogar), sobre o ComandoAuditado."""
from __future__ import annotations

from datetime import datetime
from typing import ClassVar, Protocol
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import MedidaProtetivaOutput
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases.medida_protetiva._comum import carregar_medida
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class _PedidoAlteracao(Protocol):
    medida_id: UUID


class AlteracaoMedida[D: _PedidoAlteracao](ComandoAuditado[MedidaProtetiva, D, MedidaProtetivaOutput]):
    mensagem_acesso: ClassVar[str]

    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repo_medida = repositorio_medida

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_MEDIDAS, self.mensagem_acesso, chave="medida.apenas_delegado")

    async def _carregar(self, ator: Ator, dados: D) -> MedidaProtetiva:
        return await carregar_medida(self._repo_medida, dados.medida_id)

    async def _salvar(self, entidade: MedidaProtetiva) -> None:
        await self._repo_medida.salvar(entidade)

    async def _saida(self, entidade: MedidaProtetiva, ator: Ator, agora: datetime) -> MedidaProtetivaOutput:
        return MedidaProtetivaOutput(
            id=entidade.id,
            numero_referencia=entidade.numero_referencia,
            ocorrencia_id=entidade.ocorrencia_id,
            delegado_id=entidade.delegado_id,
            vitima_id=entidade.vitima_id,
            agressor_id=entidade.agressor_id,
            tipos_restricao=entidade.tipos_restricao,
            distancia_minima_metros=entidade.distancia_minima_metros,
            data_inicio=entidade.data_inicio.isoformat(),
            prazo_dias=entidade.prazo_dias,
            data_vencimento=entidade.data_vencimento.isoformat(),
            dias_restantes=entidade.dias_restantes(data_operacional(agora)),
            status=entidade.status.value,
            condicoes_especificas=entidade.condicoes_especificas,
            motivo_revogacao=entidade.motivo_revogacao,
            justificativa_renovacao=entidade.justificativa_renovacao,
            criada_em=entidade.criada_em.isoformat(),
        )
