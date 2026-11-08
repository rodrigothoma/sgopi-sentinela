"""
Caso de uso: RegistrarOcorrenciaPolicial (RF01* — Must Have do MVP)

Orquestra a criação do agregado Ocorrencia via factory e delega a persistência
às portas de saída. Não conhece FastAPI nem SQLAlchemy.

Itens apreendidos são opcionais no registro (UC01 cenário alternativo I → UC03/RF03):
entram na mesma transação, com lacre único em toda a base e auditoria por item.
"""
from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_registrar_ocorrencia_policial import (
    InterfaceRegistrarOcorrenciaPolicial,
    RegistrarOcorrenciaInput,
    RegistrarOcorrenciaOutput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases.ocorrencia._comum import auditoria_registro_item, exigir_lacre_inedito, montar_item, tipo_envolvido
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.ocorrencia.apreensao import ItemApreendido
from domain.ocorrencia.entity import Envolvido, Ocorrencia, OrigemOcorrencia, TipificacaoPenal
from domain.ocorrencia.prioridade import PrioridadeOcorrencia, interpretar_prioridade
from domain.shared.geo import Coordenada
from domain.shared.numeracao import TipoNumeracao
from domain.usuario.entity import Papel

# Registro policial só pelo Agente; comunicação pública só pelo ator de sistema CIDADAO.
_PAPEL_POR_ORIGEM = {OrigemOcorrencia.POLICIAL: Papel.AGENTE, OrigemOcorrencia.PUBLICA: Papel.CIDADAO}


class RegistrarOcorrenciaPolicial(InterfaceRegistrarOcorrenciaPolicial):
    """Implementação do caso de uso de registro de ocorrência policial."""

    def __init__(
        self,
        repositorio: RepositorioOcorrencia,
        uow: UnidadeDeTrabalho,
        relogio: Relogio,
        gerador_protocolo: GeradorNumeroSequencial,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repositorio = repositorio
        self._uow = uow
        self._relogio = relogio
        self._gerador_protocolo = gerador_protocolo
        self._auditoria = auditoria

    async def executar(self, ator: Ator, input_dto: RegistrarOcorrenciaInput) -> RegistrarOcorrenciaOutput:
        ator.exigir_papel(_PAPEL_POR_ORIGEM[input_dto.origem])
        agora = self._relogio.agora()
        itens = [montar_item(i, agora=agora, por_id=ator.id) for i in input_dto.itens_apreendidos]
        prioridade = interpretar_prioridade(input_dto.prioridade)
        async with self._uow:
            for item in itens:
                await exigir_lacre_inedito(self._repositorio, item)
            numero_protocolo = await self._gerador_protocolo.proximo(TipoNumeracao.PROTOCOLO, agora.year)
            ocorrencia = _registrar(ator, input_dto, numero_protocolo, itens, prioridade, agora)
            await self._repositorio.salvar(ocorrencia)
            await self._auditoria.registrar(_auditoria(ator, ocorrencia, sugerida=prioridade is None, agora=agora))
            for item in ocorrencia.itens_apreendidos:
                await self._auditoria.registrar(auditoria_registro_item(ator, ocorrencia, item, agora))
            await self._uow.commit()
        return RegistrarOcorrenciaOutput(
            ocorrencia_id=ocorrencia.id,
            numero_protocolo=ocorrencia.numero_protocolo,
            status=ocorrencia.status.value,
            criada_em=ocorrencia.criada_em.isoformat(),
            prioridade=ocorrencia.prioridade.value,
        )


def _registrar(
    ator: Ator,
    entrada: RegistrarOcorrenciaInput,
    numero_protocolo: str,
    itens: list[ItemApreendido],
    prioridade: PrioridadeOcorrencia | None,
    agora: datetime,
) -> Ocorrencia:
    """Sem prioridade informada, o domínio sugere uma pela natureza (registrada como sugerida na auditoria)."""
    return Ocorrencia.registrar(
        agente_policial_id=ator.id,
        natureza=entrada.natureza,
        descricao=entrada.descricao,
        localizacao=entrada.localizacao,
        coordenada=Coordenada(entrada.latitude, entrada.longitude),
        data_hora_fato=entrada.data_hora_fato,
        numero_protocolo=numero_protocolo,
        agora=agora,
        envolvidos=[
            Envolvido(nome=e.nome, tipo=tipo_envolvido(e.tipo), documento=e.documento, email=e.email, telefone=e.telefone)
            for e in entrada.envolvidos
        ],
        tipificacoes=[TipificacaoPenal(artigo=t.artigo, descricao=t.descricao) for t in entrada.tipificacoes],
        itens_apreendidos=itens,
        origem=entrada.origem,
        codigo_acompanhamento_hash=entrada.codigo_acompanhamento_hash,
        prioridade=prioridade,
    )


def _auditoria(ator: Ator, ocorrencia: Ocorrencia, *, sugerida: bool, agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.OCORRENCIA_REGISTRAR,
        entidade=EntidadeAuditada.OCORRENCIA,
        entidade_id=str(ocorrencia.id),
        dados_depois={
            "status": ocorrencia.status.value,
            "protocolo": ocorrencia.numero_protocolo,
            "origem": ocorrencia.origem.value,
            "prioridade": ocorrencia.prioridade.value,
            "prioridade_sugerida": sugerida,
            "itens_apreendidos": len(ocorrencia.itens_apreendidos),
        },
        ip=ator.ip,
    )
