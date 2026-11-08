"""Conversão Viatura → ViaturaOutput, compartilhada por frota, telemetria e despacho."""
from datetime import datetime

from application.ports.inbound.interface_gerir_viaturas import ViaturaOutput
from domain.viatura.entity import Viatura


def para_output(v: Viatura, agora: datetime, max_idade: int) -> ViaturaOutput:
    """O sinal (ONLINE/SEM_SINAL) depende de `agora`: a mesma viatura muda de sinal sem ser salva."""
    p = v.ultima_posicao
    return ViaturaOutput(
        id=v.id,
        prefixo=v.prefixo,
        placa=v.placa,
        situacao=v.situacao.value,
        latitude=p.coordenada.latitude if p else None,
        longitude=p.coordenada.longitude if p else None,
        posicao_registrada_em=p.registrada_em.isoformat() if p else None,
        sinal=v.sinal(agora, max_idade).value,
        versao=v.versao,
    )
