"""Caso de uso: Renovar Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import InterfaceRenovarMedida, RenovarMedidaInput
from application.use_cases.medida_protetiva._alteracao import AlteracaoMedida
from domain.auditoria.evento import EventoAuditoria
from domain.medida_protetiva.auditoria import MedidaRenovada
from domain.medida_protetiva.entity import MedidaProtetiva


class RenovarMedida(AlteracaoMedida[RenovarMedidaInput], InterfaceRenovarMedida):
    mensagem_acesso = "Apenas o Delegado de Polícia pode renovar medidas protetivas."

    async def _aplicar(self, entidade: MedidaProtetiva, ator: Ator, dados: RenovarMedidaInput, agora: datetime) -> EventoAuditoria:
        vencimento_anterior = entidade.data_vencimento
        entidade.renovar(dias_adicionais=dados.dias_adicionais, justificativa=dados.justificativa, instante=agora)
        return MedidaRenovada.de(entidade, vencimento_anterior, dados.dias_adicionais, dados.justificativa)
