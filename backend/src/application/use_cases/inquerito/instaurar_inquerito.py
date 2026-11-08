"""Caso de uso: Instaurar Inquérito Policial (RF06 / UC06)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_inqueritos import (
    InqueritoOutput,
    InstaurarInqueritoInput,
    InterfaceInstaurarInquerito,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.inquerito._mapeadores import para_inquerito_output, para_resumo_ocorrencia
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.inquerito.entity import Inquerito
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.numeracao import TipoNumeracao
from domain.usuario.permissoes import Permissao


class InstaurarInquerito(InterfaceInstaurarInquerito):
    def __init__(
        self,
        repositorio_inquerito: RepositorioInquerito,
        repositorio_ocorrencia: RepositorioOcorrencia,
        gerador_numero: GeradorNumeroSequencial,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repo_inquerito = repositorio_inquerito
        self._repo_ocorrencia = repositorio_ocorrencia
        self._gerador = gerador_numero
        self._relogio = relogio
        self._uow = uow
        self._auditoria = auditoria

    async def executar(self, ator: Ator, input_dto: InstaurarInqueritoInput) -> InqueritoOutput:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia possui competência para instaurar inquérito policial.", chave="inquerito.apenas_delegado")
        ocorrencias_ids = list(input_dto.ocorrencias_iniciais_ids or [])
        ocorrencias = [await self._carregar_vinculavel(oc_id) for oc_id in ocorrencias_ids]
        agora = self._relogio.agora()
        async with self._uow:
            inquerito = Inquerito.instaurar(
                numero=await self._gerador.proximo(TipoNumeracao.INQUERITO, agora.year),
                ementa=input_dto.ementa,
                delegado_id=ator.id,
                instante=agora,
                ocorrencias_iniciais_ids=ocorrencias_ids,
            )
            await self._repo_inquerito.salvar(inquerito)
            for oc in ocorrencias:
                oc.vincular_inquerito(inquerito.id, agora)
                await self._repo_ocorrencia.salvar(oc)
            await self._auditoria.registrar(_auditoria(ator, inquerito, ocorrencias_ids, agora))
            await self._uow.commit()
        return para_inquerito_output(inquerito, [para_resumo_ocorrencia(oc) for oc in ocorrencias])

    async def _carregar_vinculavel(self, ocorrencia_id: UUID) -> Ocorrencia:
        ocorrencia = await obter_ou_falhar(
            self._repo_ocorrencia.buscar_por_id,
            ocorrencia_id,
            f"Ocorrência {ocorrencia_id} não encontrada.",
            chave="ocorrencia.nao_encontrada",
            ocorrencia_id=str(ocorrencia_id),
        )
        ocorrencia.exigir_vinculavel()
        return ocorrencia


def _auditoria(ator: Ator, inquerito: Inquerito, ocorrencias_ids: list[UUID], agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.INQUERITO_INSTAURAR,
        entidade=EntidadeAuditada.INQUERITO,
        entidade_id=str(inquerito.id),
        dados_depois={
            "numero": inquerito.numero,
            "ementa": inquerito.ementa,
            "ocorrencias_vinculadas": [str(x) for x in ocorrencias_ids],
        },
        ip=ator.ip,
    )
