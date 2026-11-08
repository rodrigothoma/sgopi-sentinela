"""Caso de uso: Renovar Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    InterfaceRenovarMedida,
    MedidaProtetivaOutput,
    RenovarMedidaInput,
)
from application.use_cases.medida_protetiva._comum import ComandoSobreMedida
from domain.auditoria.catalogo import OperacaoAuditada
from domain.medida_protetiva.entity import MedidaProtetiva


class RenovarMedida(ComandoSobreMedida[RenovarMedidaInput], InterfaceRenovarMedida):
    operacao = OperacaoAuditada.MEDIDA_PROTETIVA_RENOVAR
    mensagem_acesso = "Apenas o Delegado de Polícia pode renovar medidas protetivas."

    async def executar(self, ator: Ator, input_dto: RenovarMedidaInput) -> MedidaProtetivaOutput:
        return await self._executar_comando(ator, input_dto.medida_id, input_dto)

    def _estado_antes(self, entidade: MedidaProtetiva) -> dict[str, object]:
        return {"data_vencimento": entidade.data_vencimento.isoformat(), "prazo_dias": entidade.prazo_dias}

    async def _aplicar(self, entidade: MedidaProtetiva, ator: Ator, entrada: RenovarMedidaInput, agora: datetime) -> None:
        entidade.renovar(dias_adicionais=entrada.dias_adicionais, justificativa=entrada.justificativa, instante=agora)

    def _estado_depois(self, entidade: MedidaProtetiva, entrada: RenovarMedidaInput) -> dict[str, object]:
        return {
            "data_vencimento": entidade.data_vencimento.isoformat(),
            "prazo_dias": entidade.prazo_dias,
            "dias_adicionais": entrada.dias_adicionais,
            "justificativa": entrada.justificativa,
        }
