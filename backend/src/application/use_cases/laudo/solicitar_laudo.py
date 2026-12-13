"""Caso de uso: Solicitar Laudo Pericial (RF07 / UC07 / sq07)."""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_laudos import (
    InterfaceSolicitarLaudo,
    LaudoOutput,
    SolicitarLaudoInput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial, TipoDocumentoSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoCriacaoAuditado
from application.use_cases._comum import obter_ou_falhar
from domain.auditoria.evento import EventoAuditoria
from domain.laudo.auditoria import LaudoSolicitado
from domain.laudo.entity import LaudoPericial, TipoPericia
from domain.shared.enums import interpretar_enum
from domain.usuario.permissoes import Permissao

from ._mapeadores import para_laudo_output


class SolicitarLaudo(ComandoCriacaoAuditado[LaudoPericial, SolicitarLaudoInput, LaudoOutput], InterfaceSolicitarLaudo):
    """Template ``ComandoCriacaoAuditado``: referências, número e laudo confirmados na mesma transação."""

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
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repo_laudo = repositorio_laudo
        self._repo_ocorrencia = repositorio_ocorrencia
        self._repo_inquerito = repositorio_inquerito
        self._gerador = gerador_numero

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.SOLICITAR_LAUDO, "Apenas autoridade policial ou perito pode requisitar/iniciar requisição de perícia.", chave="laudo.apenas_autoridade")

    async def _criar(self, ator: Ator, dados: SolicitarLaudoInput, agora: datetime) -> tuple[LaudoPericial, EventoAuditoria]:
        await self._exigir_vinculos(dados)
        tipo_enum = interpretar_enum(TipoPericia, dados.tipo_pericia, "laudo.tipo_invalido", "Tipo de perícia inválido: {valor}")
        laudo = LaudoPericial.solicitar(
            numero_referencia=await self._gerador.proximo(TipoDocumentoSequencial.LAUDO, agora.year),
            tipo_pericia=tipo_enum,
            descricao_solicitacao=dados.descricao_solicitacao,
            solicitante_id=ator.id,
            instante=agora,
            ocorrencia_id=dados.ocorrencia_id,
            inquerito_id=dados.inquerito_id,
            item_apreendido_id=dados.item_apreendido_id,
        )
        return laudo, LaudoSolicitado.de(laudo)

    async def _exigir_vinculos(self, dados: SolicitarLaudoInput) -> None:
        """Ocorrência e inquérito informados precisam existir."""
        if dados.ocorrencia_id:
            await obter_ou_falhar(
                self._repo_ocorrencia.buscar_por_id,
                dados.ocorrencia_id,
                "Ocorrência vinculada não encontrada.",
                chave="ocorrencia.nao_encontrada",
                ocorrencia_id=str(dados.ocorrencia_id),
            )
        if dados.inquerito_id:
            await obter_ou_falhar(
                self._repo_inquerito.buscar_por_id,
                dados.inquerito_id,
                "Inquérito vinculado não encontrado.",
                chave="inquerito.nao_encontrado",
                inquerito_id=str(dados.inquerito_id),
            )

    async def _salvar(self, entidade: LaudoPericial) -> None:
        await self._repo_laudo.salvar(entidade)

    async def _saida(self, entidade: LaudoPericial, ator: Ator, agora: datetime) -> LaudoOutput:
        return para_laudo_output(entidade)
