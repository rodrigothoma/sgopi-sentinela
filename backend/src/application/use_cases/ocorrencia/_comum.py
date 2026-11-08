"""Regras de aplicação compartilhadas pelos casos de uso de ocorrência.

Aqui moram a política de consulta (quem enxerga qual ocorrência) e a montagem dos itens
apreendidos, usadas tanto pelo registro concomitante (RF01*) quanto pelo inventário (RF03).
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_apreensoes import RegistrarItemApreendidoInput
from application.ports.inbound.interface_registrar_ocorrencia_policial import ItemApreendidoInputDTO
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases._comum import carregar_ocorrencia
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.ocorrencia.apreensao import EstadoConservacao, ItemApreendido, TipoItemApreendido, UnidadeMedida
from domain.ocorrencia.entity import Ocorrencia, TipoEnvolvido
from domain.shared.enums import interpretar_enum
from domain.shared.exceptions import AcessoNegadoError, ConflitoError
from domain.usuario.entity import Papel
from domain.usuario.permissoes import Permissao


async def carregar_autorizada(
    repositorio: RepositorioOcorrencia, ator: Ator, ocorrencia_id: UUID
) -> Ocorrencia:
    """Aplica a política única de consulta usada por detalhe e evidências."""
    ator.exigir(Permissao.CONSULTAR_OCORRENCIAS)
    ocorrencia = await carregar_ocorrencia(repositorio, ocorrencia_id)
    if ator.papel == Papel.AGENTE and ocorrencia.agente_policial_id != ator.id:
        raise AcessoNegadoError(
            "Somente o agente autor pode consultar esta ocorrência.",
            chave="ocorrencia.nao_e_autor",
        )
    return ocorrencia


def tipo_envolvido(valor: str) -> TipoEnvolvido:
    return interpretar_enum(TipoEnvolvido, valor, "envolvido.tipo_invalido", "Tipo de envolvido inválido: {valor}")


def montar_item(dto: RegistrarItemApreendidoInput | ItemApreendidoInputDTO, *, agora: datetime, por_id: UUID) -> ItemApreendido:
    """DTO → entidade (valida enums e regras do item); compartilhado com o registro concomitante (RF01*)."""
    return ItemApreendido(
        tipo=interpretar_enum(TipoItemApreendido, dto.tipo, "apreensao.tipo_invalido"),
        descricao=dto.descricao,
        quantidade=dto.quantidade,
        unidade=interpretar_enum(UnidadeMedida, dto.unidade, "apreensao.unidade_invalida"),
        estado_conservacao=interpretar_enum(EstadoConservacao, dto.estado_conservacao, "apreensao.estado_invalido"),
        numero_lacre=dto.numero_lacre,
        numero_serie=dto.numero_serie,
        marca=dto.marca,
        calibre=dto.calibre,
        localizacao_deposito=dto.localizacao_deposito,
        registrado_em=agora,
        registrado_por_id=por_id,
    )


async def exigir_lacre_inedito(repositorio: RepositorioOcorrencia, item: ItemApreendido) -> None:
    """UC03 exceção I: o lacre é único em toda a base."""
    if await repositorio.lacre_em_uso(item.numero_lacre):
        raise ConflitoError(
            f"Lacre {item.numero_lacre} já cadastrado.", chave="apreensao.lacre_duplicado", numero_lacre=item.numero_lacre
        )


def auditoria_registro_item(ator: Ator, ocorrencia: Ocorrencia, item: ItemApreendido, agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.APREENSAO_REGISTRAR,
        entidade=EntidadeAuditada.ITEM_APREENDIDO,
        entidade_id=str(item.id),
        dados_depois={
            "ocorrencia_id": str(ocorrencia.id),
            "tipo": item.tipo.value,
            "numero_lacre": item.numero_lacre,
            "quantidade": item.quantidade,
            "unidade": item.unidade.value,
            "localizacao_deposito": item.localizacao_deposito,
        },
        ip=ator.ip,
    )
