"""Caso de uso: Instaurar Inquérito Policial (RF06 / UC06)."""
from __future__ import annotations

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

        agora = self._relogio.agora()
        numero = await self._gerador.proximo(TipoNumeracao.INQUERITO, agora.year)

        # Validar e carregar ocorrências iniciais se informadas
        ocorrencias_carregadas = []
        ocorrencias_ids = list(input_dto.ocorrencias_iniciais_ids or [])
        for oc_id in ocorrencias_ids:
            oc = await obter_ou_falhar(
                self._repo_ocorrencia.buscar_por_id,
                oc_id,
                f"Ocorrência {oc_id} não encontrada.",
                chave="ocorrencia.nao_encontrada",
                ocorrencia_id=str(oc_id),
            )
            oc.exigir_vinculavel()
            ocorrencias_carregadas.append(oc)

        inquerito = Inquerito.instaurar(
            numero=numero,
            ementa=input_dto.ementa,
            delegado_id=ator.id,
            instante=agora,
            ocorrencias_iniciais_ids=ocorrencias_ids,
        )

        async with self._uow:
            await self._repo_inquerito.salvar(inquerito)
            for oc in ocorrencias_carregadas:
                oc.vincular_inquerito(inquerito.id, agora)
                await self._repo_ocorrencia.salvar(oc)

            await self._auditoria.registrar(
                RegistroAuditoria(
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
            )
            await self._uow.commit()

        resumos = [para_resumo_ocorrencia(oc) for oc in ocorrencias_carregadas]

        return para_inquerito_output(inquerito, resumos)
