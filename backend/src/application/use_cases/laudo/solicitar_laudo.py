"""Caso de uso: Solicitar Laudo Pericial (RF07 / UC07 / sq07)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_laudos import (
    InterfaceSolicitarLaudo,
    LaudoOutput,
    SolicitarLaudoInput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.laudo.entity import LaudoPericial, TipoPericia
from domain.shared.enums import interpretar_enum
from domain.shared.numeracao import TipoNumeracao
from domain.usuario.permissoes import Permissao

from ._mapeadores import para_laudo_output


class SolicitarLaudo(InterfaceSolicitarLaudo):
    def __init__(
        self,
        repositorio_laudo: RepositorioLaudoPericial,
        repositorio_ocorrencia: RepositorioOcorrencia,
        repositorio_inquerito: RepositorioInquerito,
        gerador_numero: GeradorNumeroSequencial,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repo_laudo = repositorio_laudo
        self._repo_ocorrencia = repositorio_ocorrencia
        self._repo_inquerito = repositorio_inquerito
        self._gerador = gerador_numero
        self._relogio = relogio
        self._uow = uow
        self._auditoria = auditoria

    async def executar(self, ator: Ator, input_dto: SolicitarLaudoInput) -> LaudoOutput:
        ator.exigir(Permissao.SOLICITAR_LAUDO, "Apenas autoridade policial ou perito pode requisitar/iniciar requisição de perícia.", chave="laudo.apenas_autoridade")
        await self._exigir_vinculos_existentes(input_dto)
        tipo = interpretar_enum(TipoPericia, input_dto.tipo_pericia, "laudo.tipo_invalido", "Tipo de perícia inválido: {valor}")
        agora = self._relogio.agora()
        async with self._uow:
            laudo = LaudoPericial.solicitar(
                numero_referencia=await self._gerador.proximo(TipoNumeracao.LAUDO, agora.year),
                tipo_pericia=tipo,
                descricao_solicitacao=input_dto.descricao_solicitacao,
                solicitante_id=ator.id,
                instante=agora,
                ocorrencia_id=input_dto.ocorrencia_id,
                inquerito_id=input_dto.inquerito_id,
                item_apreendido_id=input_dto.item_apreendido_id,
            )
            await self._repo_laudo.salvar(laudo)
            await self._auditoria.registrar(_auditoria(ator, laudo, agora))
            await self._uow.commit()
        return para_laudo_output(laudo)

    async def _exigir_vinculos_existentes(self, entrada: SolicitarLaudoInput) -> None:
        if entrada.ocorrencia_id:
            await obter_ou_falhar(
                self._repo_ocorrencia.buscar_por_id,
                entrada.ocorrencia_id,
                "Ocorrência vinculada não encontrada.",
                chave="ocorrencia.nao_encontrada",
                ocorrencia_id=str(entrada.ocorrencia_id),
            )
        if entrada.inquerito_id:
            await obter_ou_falhar(
                self._repo_inquerito.buscar_por_id,
                entrada.inquerito_id,
                "Inquérito vinculado não encontrado.",
                chave="inquerito.nao_encontrado",
                inquerito_id=str(entrada.inquerito_id),
            )


def _auditoria(ator: Ator, laudo: LaudoPericial, agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.LAUDO_SOLICITAR,
        entidade=EntidadeAuditada.LAUDO_PERICIAL,
        entidade_id=str(laudo.id),
        dados_depois={
            "numero_referencia": laudo.numero_referencia,
            "tipo_pericia": laudo.tipo_pericia.value,
            "ocorrencia_id": str(laudo.ocorrencia_id) if laudo.ocorrencia_id else None,
            "inquerito_id": str(laudo.inquerito_id) if laudo.inquerito_id else None,
        },
        ip=ator.ip,
    )
