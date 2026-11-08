"""Base dos comandos sobre uma medida protetiva já concedida (renovar, revogar)."""
from __future__ import annotations

from datetime import datetime
from typing import ClassVar
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import MedidaProtetivaOutput
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.auditoria.catalogo import EntidadeAuditada
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class ComandoSobreMedida[I](ComandoAuditado[MedidaProtetiva, I, MedidaProtetivaOutput]):
    """Ato privativo do Delegado sobre uma medida existente; a saída traz os dias restantes do dia operacional."""

    entidade_auditada = EntidadeAuditada.MEDIDA_PROTETIVA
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

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> MedidaProtetiva:
        return await obter_ou_falhar(
            self._repo_medida.buscar_por_id,
            entidade_id,
            "Medida protetiva não encontrada.",
            chave="medida.nao_encontrada",
            medida_id=str(entidade_id),
        )

    async def _salvar(self, entidade: MedidaProtetiva) -> None:
        await self._repo_medida.salvar(entidade)

    async def _saida(self, entidade: MedidaProtetiva, ator: Ator, agora: datetime) -> MedidaProtetivaOutput:
        return para_medida_output(entidade, hoje=data_operacional(agora))
