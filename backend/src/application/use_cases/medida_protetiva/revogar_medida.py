"""Caso de uso: Revogar Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import InterfaceRevogarMedida, RevogarMedidaInput
from application.use_cases.medida_protetiva._alteracao import AlteracaoMedida
from domain.auditoria.evento import EventoAuditoria
from domain.medida_protetiva.auditoria import MedidaRevogada
from domain.medida_protetiva.entity import MedidaProtetiva


class RevogarMedida(AlteracaoMedida[RevogarMedidaInput], InterfaceRevogarMedida):
    mensagem_acesso = "Apenas o Delegado de Polícia pode revogar medidas protetivas."

    async def _aplicar(self, entidade: MedidaProtetiva, ator: Ator, dados: RevogarMedidaInput, agora: datetime) -> EventoAuditoria:
        status_anterior = entidade.status.value
        entidade.revogar(motivo=dados.motivo, instante=agora)
        return MedidaRevogada.de(entidade, status_anterior, dados.motivo)
