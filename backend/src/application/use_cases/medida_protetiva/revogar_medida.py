"""Caso de uso: Revogar Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    InterfaceRevogarMedida,
    MedidaProtetivaOutput,
    RevogarMedidaInput,
)
from application.use_cases.medida_protetiva._comum import ComandoSobreMedida
from domain.auditoria.catalogo import OperacaoAuditada
from domain.medida_protetiva.entity import MedidaProtetiva


class RevogarMedida(ComandoSobreMedida[RevogarMedidaInput], InterfaceRevogarMedida):
    operacao = OperacaoAuditada.MEDIDA_PROTETIVA_REVOGAR
    mensagem_acesso = "Apenas o Delegado de Polícia pode revogar medidas protetivas."

    async def executar(self, ator: Ator, input_dto: RevogarMedidaInput) -> MedidaProtetivaOutput:
        return await self._executar_comando(ator, input_dto.medida_id, input_dto)

    def _estado_antes(self, entidade: MedidaProtetiva) -> dict[str, object]:
        return {"status": entidade.status.value}

    async def _aplicar(self, entidade: MedidaProtetiva, ator: Ator, entrada: RevogarMedidaInput, agora: datetime) -> None:
        entidade.revogar(motivo=entrada.motivo, instante=agora)

    def _estado_depois(self, entidade: MedidaProtetiva, entrada: RevogarMedidaInput) -> dict[str, object]:
        return {"status": entidade.status.value, "motivo_revogacao": entrada.motivo}
