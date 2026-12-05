"""Carregadores de ocorrência compartilhados pelos casos de uso de ocorrência e de despacho."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases._comum import obter_ou_falhar
from domain.ocorrencia.entity import Ocorrencia
from domain.shared.exceptions import AcessoNegadoError
from domain.usuario.entity import Papel
from domain.usuario.permissoes import Permissao


async def carregar_ocorrencia(repositorio: RepositorioOcorrencia, ocorrencia_id: UUID) -> Ocorrencia:
    return await obter_ou_falhar(repositorio.buscar_por_id, ocorrencia_id, "Ocorrência não encontrada.", chave="ocorrencia.not_found")


async def carregar_autorizada(repositorio: RepositorioOcorrencia, ator: Ator, ocorrencia_id: UUID) -> Ocorrencia:
    """Aplica a política única de consulta usada por detalhe, linha do tempo e evidências."""
    ator.exigir(Permissao.CONSULTAR_OCORRENCIAS)
    ocorrencia = await carregar_ocorrencia(repositorio, ocorrencia_id)
    if ator.papel == Papel.AGENTE and ocorrencia.agente_policial_id != ator.id:
        raise AcessoNegadoError(
            "Somente o agente autor pode consultar esta ocorrência.",
            chave="ocorrencia.nao_e_autor",
        )
    return ocorrencia
