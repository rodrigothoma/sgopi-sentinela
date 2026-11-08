"""Caso de uso: Conceder Medida Protetiva (RF09 / UC09 / sq09)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    ConcederMedidaInput,
    InterfaceConcederMedida,
    MedidaProtetivaOutput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.numeracao import TipoNumeracao
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class ConcederMedida(InterfaceConcederMedida):
    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        repositorio_ocorrencia: RepositorioOcorrencia,
        gerador_numero: GeradorNumeroSequencial,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repo_medida = repositorio_medida
        self._repo_ocorrencia = repositorio_ocorrencia
        self._gerador = gerador_numero
        self._relogio = relogio
        self._uow = uow
        self._auditoria = auditoria

    async def executar(self, ator: Ator, input_dto: ConcederMedidaInput) -> MedidaProtetivaOutput:
        ator.exigir(Permissao.GERIR_MEDIDAS, "Apenas o Delegado de Polícia pode formalizar concessão de medidas protetivas.", chave="medida.apenas_delegado")
        await obter_ou_falhar(
            self._repo_ocorrencia.buscar_por_id,
            input_dto.ocorrencia_id,
            "Ocorrência de origem não encontrada.",
            chave="ocorrencia.nao_encontrada",
            ocorrencia_id=str(input_dto.ocorrencia_id),
        )
        agora = self._relogio.agora()
        async with self._uow:
            numero = await self._gerador.proximo(TipoNumeracao.MEDIDA_PROTETIVA, agora.year)
            medida = _conceder(ator, input_dto, numero, agora)
            await self._repo_medida.salvar(medida)
            await self._auditoria.registrar(_auditoria(ator, medida, agora))
            await self._uow.commit()
        return para_medida_output(medida, hoje=data_operacional(agora))


def _conceder(ator: Ator, entrada: ConcederMedidaInput, numero: str, agora: datetime) -> MedidaProtetiva:
    """Sem data de início informada, a medida começa no dia operacional (fuso da delegacia)."""
    return MedidaProtetiva.conceder(
        numero_referencia=numero,
        ocorrencia_id=entrada.ocorrencia_id,
        delegado_id=ator.id,
        vitima_id=entrada.vitima_id,
        agressor_id=entrada.agressor_id,
        tipos_restricao=entrada.tipos_restricao,
        data_inicio=entrada.data_inicio or data_operacional(agora),
        prazo_dias=entrada.prazo_dias,
        instante=agora,
        distancia_minima_metros=entrada.distancia_minima_metros,
        condicoes_especificas=entrada.condicoes_especificas,
    )


def _auditoria(ator: Ator, medida: MedidaProtetiva, agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.MEDIDA_PROTETIVA_CONCEDER,
        entidade=EntidadeAuditada.MEDIDA_PROTETIVA,
        entidade_id=str(medida.id),
        dados_depois={
            "numero_referencia": medida.numero_referencia,
            "ocorrencia_id": str(medida.ocorrencia_id),
            "vitima_id": str(medida.vitima_id),
            "agressor_id": str(medida.agressor_id),
            "tipos_restricao": medida.tipos_restricao,
            "prazo_dias": medida.prazo_dias,
            "data_vencimento": medida.data_vencimento.isoformat(),
        },
        ip=ator.ip,
    )
