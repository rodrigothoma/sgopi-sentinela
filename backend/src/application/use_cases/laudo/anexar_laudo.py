"""Caso de uso: Anexar Laudo Pericial Concluído com Hash SHA-256 (RF07 / UC07 / RNF03)."""
from __future__ import annotations

import hashlib
from datetime import datetime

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
from application.use_cases.laudo._comum import carregar_laudo
from domain.auditoria.evento import EventoAuditoria
from domain.laudo.auditoria import LaudoAnexado
from domain.laudo.entity import LaudoPericial
from domain.shared.exceptions import ValorInvalidoError
from domain.usuario.permissoes import Permissao

from ._mapeadores import para_laudo_output


def _exigir_pdf_nao_vazio(dados: AnexarLaudoInput) -> None:
    if not dados.nome_arquivo.lower().endswith(".pdf"):
        raise ValorInvalidoError(
            "O documento do laudo pericial deve estar obrigatoriamente no formato PDF.",
            chave="laudo.formato_invalido",
        )
    if len(dados.conteudo_arquivo) == 0:
        raise ValorInvalidoError("Arquivo de laudo pericial vazio.", chave="laudo.arquivo_vazio")


class AnexarLaudo(ComandoAuditado[LaudoPericial, AnexarLaudoInput, LaudoOutput], InterfaceAnexarLaudo):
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

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.ANEXAR_LAUDO, "Apenas o Perito Criminal responsável ou Delegado pode homologar e anexar laudo pericial.", chave="laudo.apenas_perito")

    async def _carregar(self, ator: Ator, dados: AnexarLaudoInput) -> LaudoPericial:
        return await carregar_laudo(self._repo, dados.laudo_id)

    async def _aplicar(self, entidade: LaudoPericial, ator: Ator, dados: AnexarLaudoInput, agora: datetime) -> EventoAuditoria:
        """Valida → guarda o PDF → registra seu SHA-256 no laudo (integridade conferida no download).

        O arquivo só é gravado depois de o domínio aceitar o anexo; se a transação falhar depois
        disso, ``_compensar`` o remove (sem PDF órfão, N-04).
        """
        _exigir_pdf_nao_vazio(dados)
        entidade.exigir_anexavel(dados.conclusoes_tecnicas)
        hash_sha256 = hashlib.sha256(dados.conteudo_arquivo).hexdigest()
        chave_armazenamento = await self._armazenamento.salvar(dados.conteudo_arquivo, dados.nome_arquivo)
        try:
            entidade.anexar_laudo_concluido(
                perito_id=ator.id,
                conclusoes_tecnicas=dados.conclusoes_tecnicas,
                arquivo_chave=chave_armazenamento,
                arquivo_nome=dados.nome_arquivo,
                hash_sha256=hash_sha256,
                instante=agora,
            )
        except Exception:
            await self._armazenamento.remover(chave_armazenamento)
            raise
        return LaudoAnexado.de(entidade)

    async def _compensar(self, entidade: LaudoPericial) -> None:
        """Só roda se ``_aplicar`` concluiu: a chave do laudo é a do arquivo gravado nesta execução."""
        if entidade.arquivo_chave:
            await self._armazenamento.remover(entidade.arquivo_chave)

    async def _salvar(self, entidade: LaudoPericial) -> None:
        await self._repo.salvar(entidade)

    async def _saida(self, entidade: LaudoPericial, ator: Ator, agora: datetime) -> LaudoOutput:
        return para_laudo_output(entidade)
