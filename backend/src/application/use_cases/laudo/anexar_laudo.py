"""Caso de uso: Anexar Laudo Pericial Concluído com Hash SHA-256 (RF07 / UC07 / RNF03)."""
from __future__ import annotations

import hashlib
from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_laudos import (
    AnexarLaudoInput,
    InterfaceAnexarLaudo,
    LaudoOutput,
)
from application.ports.outbound.armazenamento_arquivos import ArmazenamentoArquivos
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases._comum import obter_ou_falhar
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.laudo.entity import LaudoPericial
from domain.shared.exceptions import ValorInvalidoError
from domain.usuario.permissoes import Permissao

from ._mapeadores import para_laudo_output

EXTENSAO_LAUDO = ".pdf"


class AnexarLaudo(ComandoAuditado[LaudoPericial, AnexarLaudoInput, LaudoOutput], InterfaceAnexarLaudo):
    """Homologa o laudo: guarda o PDF e registra o SHA-256 do conteúdo, conferido a cada download."""

    operacao = OperacaoAuditada.LAUDO_ANEXAR
    entidade_auditada = EntidadeAuditada.LAUDO_PERICIAL

    def __init__(
        self,
        repositorio_laudo: RepositorioLaudoPericial,
        armazenamento: ArmazenamentoArquivos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repo = repositorio_laudo
        self._armazenamento = armazenamento

    async def executar(self, ator: Ator, input_dto: AnexarLaudoInput) -> LaudoOutput:
        return await self._executar_comando(ator, input_dto.laudo_id, input_dto)

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.ANEXAR_LAUDO, "Apenas o Perito Criminal responsável ou Delegado pode homologar e anexar laudo pericial.", chave="laudo.apenas_perito")

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> LaudoPericial:
        return await obter_ou_falhar(
            self._repo.buscar_por_id,
            entidade_id,
            "Laudo pericial não encontrado.",
            chave="laudo.nao_encontrado",
            laudo_id=str(entidade_id),
        )

    async def _aplicar(self, entidade: LaudoPericial, ator: Ator, entrada: AnexarLaudoInput, agora: datetime) -> None:
        _exigir_pdf_com_conteudo(entrada)
        chave_armazenamento = await self._armazenamento.salvar(entrada.conteudo_arquivo, entrada.nome_arquivo)
        entidade.anexar_laudo_concluido(
            perito_id=ator.id,
            conclusoes_tecnicas=entrada.conclusoes_tecnicas,
            arquivo_chave=chave_armazenamento,
            arquivo_nome=entrada.nome_arquivo,
            hash_sha256=hashlib.sha256(entrada.conteudo_arquivo).hexdigest(),
            instante=agora,
        )

    async def _salvar(self, entidade: LaudoPericial) -> None:
        await self._repo.salvar(entidade)

    def _estado_depois(self, entidade: LaudoPericial, entrada: AnexarLaudoInput) -> dict[str, object]:
        return {
            "numero_referencia": entidade.numero_referencia,
            "arquivo_nome": entidade.arquivo_nome,
            "hash_sha256": entidade.hash_sha256,
            "status": entidade.status.value,
        }

    async def _saida(self, entidade: LaudoPericial, ator: Ator, agora: datetime) -> LaudoOutput:
        return para_laudo_output(entidade)


def _exigir_pdf_com_conteudo(entrada: AnexarLaudoInput) -> None:
    if not entrada.nome_arquivo.lower().endswith(EXTENSAO_LAUDO):
        raise ValorInvalidoError(
            "O documento do laudo pericial deve estar obrigatoriamente no formato PDF.",
            chave="laudo.formato_invalido",
        )
    if len(entrada.conteudo_arquivo) == 0:
        raise ValorInvalidoError("Arquivo de laudo pericial vazio.", chave="laudo.arquivo_vazio")
