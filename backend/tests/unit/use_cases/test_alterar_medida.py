"""RenovarMedida e RevogarMedida (RF09 / UC09): a saída reflete a medida inteira, inclusive o alerta já enviado."""
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from application.ports.inbound.interface_gerir_medidas_protetivas import RenovarMedidaInput, RevogarMedidaInput
from application.use_cases.medida_protetiva.renovar_medida import RenovarMedida
from application.use_cases.medida_protetiva.revogar_medida import RevogarMedida
from domain.medida_protetiva.entity import MedidaProtetiva
from tests.fakes.atores import DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, RelogioFake, UnidadeDeTrabalhoFake
from tests.fakes.repositorio_medida_fake import RepositorioMedidaProtetivaFake

CONCEDIDA_EM = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)
ALERTA_EM = datetime(2027, 2, 4, 8, 0, tzinfo=UTC)
AGORA = datetime(2027, 2, 5, 15, 0, tzinfo=UTC)


async def _medida_com_alerta_enviado(repositorio: RepositorioMedidaProtetivaFake) -> MedidaProtetiva:
    medida = MedidaProtetiva.conceder(
        numero_referencia="MP-2026-000001",
        ocorrencia_id=uuid4(),
        delegado_id=DELEGADO.id,
        vitima_id=uuid4(),
        agressor_id=uuid4(),
        tipos_restricao=["PROIBICAO_DE_CONTATO"],
        data_inicio=date(2026, 11, 9),
        prazo_dias=90,
        instante=CONCEDIDA_EM,
    )
    medida.marcar_alerta_vencimento_enviado(ALERTA_EM)
    await repositorio.salvar(medida)
    return medida


@pytest.mark.parametrize(
    ("caso_de_uso", "pedido"),
    [
        (RenovarMedida, lambda m: RenovarMedidaInput(m.id, 30, "Persistência do risco à vítima.")),
        (RevogarMedida, lambda m: RevogarMedidaInput(m.id, "Agressor mudou de cidade.")),
    ],
    ids=["renovar", "revogar"],
)
async def test_saida_traz_a_data_do_alerta_de_vencimento_ja_enviado(caso_de_uso, pedido) -> None:
    repositorio = RepositorioMedidaProtetivaFake()
    medida = await _medida_com_alerta_enviado(repositorio)
    comando = caso_de_uso(repositorio, RelogioFake(AGORA), UnidadeDeTrabalhoFake(), AuditoriaFake())

    saida = await comando.executar(DELEGADO, pedido(medida))

    assert saida.alerta_vencimento_enviado_em == ALERTA_EM.isoformat()
