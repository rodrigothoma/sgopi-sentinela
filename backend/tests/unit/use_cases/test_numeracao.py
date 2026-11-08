"""Numeração sequencial única: os prefixos e o formato dos seis documentos numerados."""
import pytest

from domain.shared.numeracao import TipoNumeracao, formatar_numero
from tests.fakes.portas_fake import GeradorNumeroSequencialFake


@pytest.mark.parametrize(
    ("tipo", "esperado"),
    [
        (TipoNumeracao.PROTOCOLO, "SGOPI-2026-000042"),
        (TipoNumeracao.INQUERITO, "IP-2026-000042"),
        (TipoNumeracao.LAUDO, "LP-2026-000042"),
        (TipoNumeracao.MEDIDA_PROTETIVA, "MP-2026-000042"),
        (TipoNumeracao.ORDEM_DESPACHO, "OD-2026-000042"),
        (TipoNumeracao.OFICIO, "OFI-2026-000042"),
    ],
)
def test_formato_prefixo_ano_e_seis_digitos(tipo: TipoNumeracao, esperado: str) -> None:
    assert formatar_numero(tipo, 2026, 42) == esperado


async def test_fake_conta_por_tipo_e_por_ano() -> None:
    gerador = GeradorNumeroSequencialFake()

    assert await gerador.proximo(TipoNumeracao.LAUDO, 2026) == "LP-2026-000001"
    assert await gerador.proximo(TipoNumeracao.LAUDO, 2026) == "LP-2026-000002"
    assert await gerador.proximo(TipoNumeracao.INQUERITO, 2026) == "IP-2026-000001"
    assert await gerador.proximo(TipoNumeracao.LAUDO, 2027) == "LP-2027-000001"


async def test_fake_pode_simular_falha() -> None:
    with pytest.raises(RuntimeError):
        await GeradorNumeroSequencialFake(falhar=True).proximo(TipoNumeracao.ORDEM_DESPACHO, 2026)
