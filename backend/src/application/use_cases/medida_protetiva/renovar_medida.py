"""Caso de uso: Renovar Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    InterfaceRenovarMedida,
    MedidaProtetivaOutput,
    RenovarMedidaInput,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class RenovarMedida(InterfaceRenovarMedida):
    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repo_medida = repositorio_medida
        self._relogio = relogio
        self._uow = uow
        self._auditoria = auditoria

    async def executar(self, ator: Ator, input_dto: RenovarMedidaInput) -> MedidaProtetivaOutput:
        ator.exigir(Permissao.GERIR_MEDIDAS, "Apenas o Delegado de Polícia pode renovar medidas protetivas.", chave="medida.apenas_delegado")

        medida = await obter_ou_falhar(
            self._repo_medida.buscar_por_id,
            input_dto.medida_id,
            "Medida protetiva não encontrada.",
            chave="medida.nao_encontrada",
            medida_id=str(input_dto.medida_id),
        )

        agora = self._relogio.agora()
        vencimento_anterior = medida.data_vencimento

        medida.renovar(
            dias_adicionais=input_dto.dias_adicionais,
            justificativa=input_dto.justificativa,
            instante=agora,
        )

        async with self._uow:
            await self._repo_medida.salvar(medida)
            await self._auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.MEDIDA_PROTETIVA_RENOVAR,
                    entidade=EntidadeAuditada.MEDIDA_PROTETIVA,
                    entidade_id=str(medida.id),
                    dados_antes={
                        "data_vencimento": vencimento_anterior.isoformat(),
                        "prazo_dias": medida.prazo_dias - input_dto.dias_adicionais,
                    },
                    dados_depois={
                        "data_vencimento": medida.data_vencimento.isoformat(),
                        "prazo_dias": medida.prazo_dias,
                        "dias_adicionais": input_dto.dias_adicionais,
                        "justificativa": input_dto.justificativa,
                    },
                    ip=ator.ip,
                )
            )
            await self._uow.commit()

        return para_medida_output(medida, hoje=data_operacional(agora))
