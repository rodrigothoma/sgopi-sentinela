"""Caracterização do motor de conexões (RF06 / UC06): pontuação e textos exatos de cada critério.

Fixa o comportamento antes de o motor sair do caso de uso para o domínio.
"""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from application.ports.inbound.interface_inteligencia_areas_risco import InterfaceCalcularAreasRisco
from application.use_cases.inquerito.buscar_conexoes import BuscarConexoesOcorrencia
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.geo import Coordenada
from tests.fakes.atores import DELEGADO
from tests.unit.use_cases.test_buscar_conexoes_inquerito import FakeAreasRiscoUC, FakeRepoOcorrencia

AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
CENTRO = Coordenada(-29.7845, -55.7912)


def _validada(
    protocolo: str,
    natureza: str,
    envolvidos: list[Envolvido],
    *,
    metros_ao_norte: float = 0.0,
    horas_atras: float = 2,
) -> Ocorrencia:
    oc = Ocorrencia.registrar(
        numero_protocolo=protocolo,
        agente_policial_id=uuid4(),
        natureza=natureza,
        descricao="Descrição dos fatos para apuração formal da ocorrência policial.",
        data_hora_fato=AGORA - timedelta(hours=horas_atras),
        envolvidos=envolvidos,
        localizacao="Centro, Alegrete",
        coordenada=Coordenada(CENTRO.latitude + metros_ao_norte / 111_195, CENTRO.longitude),
        agora=AGORA - timedelta(hours=horas_atras) + timedelta(minutes=5),
    )
    oc.validar(delegado_id=uuid4(), em=AGORA, despacho="Validada formalmente pelo delegado")
    return oc


async def _conexoes(pivo: Ocorrencia, *candidatas: Ocorrencia, areas: InterfaceCalcularAreasRisco | None = None):
    uc = BuscarConexoesOcorrencia(FakeRepoOcorrencia([pivo, *candidatas]), caso_uso_areas_risco=areas)
    return await uc.executar(DELEGADO, pivo.id)


async def test_testemunha_comum_proximidade_moderada_e_janela_longa() -> None:
    pivo = _validada("P-1", "Furto", [Envolvido(nome="Carlos Andrade", tipo=TipoEnvolvido.TESTEMUNHA)], horas_atras=2)
    cand = _validada(
        "C-1", "Furto", [Envolvido(nome="Carlos Andrade", tipo=TipoEnvolvido.TESTEMUNHA)],
        metros_ao_norte=800, horas_atras=50,
    )

    [conexao] = await _conexoes(pivo, cand)

    assert conexao.motivo_conexao == (
        "Mesmo comunicante/testemunha em ambos os fatos: Carlos Andrade"
        " · Mesma natureza criminal: Furto"
        " · Proximidade geográfica: 800m"
        " · Fatos ocorridos na mesma janela de 72h (2 dias de diferença)"
    )
    assert conexao.pontuacao_relevancia == 25 + 35 + 15 + 15


async def test_area_de_risco_pelo_raio_quando_a_area_nao_lista_os_protocolos() -> None:
    pivo = _validada("P-2", "Dano", [Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)])
    cand = _validada("C-2", "Pichação", [Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)], metros_ao_norte=400)
    area = {"nome": "Zona Norte", "nivel_risco": "CRITICA", "latitude": CENTRO.latitude, "longitude": CENTRO.longitude, "raio_metros": 600}

    [conexao] = await _conexoes(pivo, cand, areas=FakeAreasRiscoUC([area]))

    assert conexao.motivo_conexao == (
        "Ambas ocorreram na mesma Área de Risco: Zona Norte [Nível CRITICA]"
        " · Proximidade geográfica: 400m"
        " · Fatos ocorridos no mesmo intervalo de 24h (0h de diferença)"
    )
    assert conexao.pontuacao_relevancia == 50 + 15 + 25


async def test_area_sem_nome_nivel_e_raio_usa_os_padroes() -> None:
    pivo = _validada("P-3", "Dano", [Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)])
    cand = _validada("C-3", "Pichação", [Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)], metros_ao_norte=450)
    area = {"latitude": CENTRO.latitude, "longitude": CENTRO.longitude}

    [conexao] = await _conexoes(pivo, cand, areas=FakeAreasRiscoUC([area]))

    assert conexao.motivo_conexao.startswith("Ambas ocorreram na mesma Área de Risco: Área de Risco [Nível ALTA]")


async def test_area_com_centro_invalido_e_ignorada() -> None:
    pivo = _validada("P-4", "Dano", [Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)])
    cand = _validada("C-4", "Pichação", [Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)], metros_ao_norte=100)
    area = {"nome": "Inválida", "latitude": 999, "longitude": CENTRO.longitude, "raio_metros": 600}

    assert await _conexoes(pivo, cand, areas=FakeAreasRiscoUC([area])) == []


class _AreasQueFalham(InterfaceCalcularAreasRisco):
    async def executar(self, dias: int = 7) -> list[dict]:
        raise RuntimeError("indisponível")


async def test_falha_no_calculo_de_areas_nao_impede_a_busca() -> None:
    pivo = _validada("P-5", "Furto", [Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)])
    cand = _validada("C-5", "Furto", [Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)], metros_ao_norte=100)

    [conexao] = await _conexoes(pivo, cand, areas=_AreasQueFalham())

    assert conexao.motivo_conexao == (
        "Mesma natureza criminal: Furto"
        " · Local imediato (< 300m de distância: 100m)"
        " · Fatos ocorridos no mesmo intervalo de 24h (0h de diferença)"
    )


async def test_mesma_pessoa_repetida_na_candidata_pontua_uma_vez() -> None:
    joao = Envolvido(nome="João Pereira Lima", tipo=TipoEnvolvido.SUSPEITO, documento="123.456.789-01")
    pivo = _validada("P-6", "Ameaça", [joao])
    cand = _validada(
        "C-6", "Lesão", [
            Envolvido(nome="João Pereira Lima", tipo=TipoEnvolvido.SUSPEITO, documento="12345678901"),
            Envolvido(nome="João Pereira Lima", tipo=TipoEnvolvido.SUSPEITO, documento="12345678901"),
        ],
        metros_ao_norte=5000, horas_atras=200,
    )

    [conexao] = await _conexoes(pivo, cand)

    assert conexao.motivo_conexao == "Mesmo suspeito identificado: João Pereira Lima (Doc: 123.456.789-01)"
    assert conexao.pontuacao_relevancia == 120


async def test_nome_generico_ou_curto_nao_identifica_pessoa() -> None:
    pivo = _validada("P-7", "Ameaça", [Envolvido(nome="Desconhecido", tipo=TipoEnvolvido.SUSPEITO)])
    cand = _validada("C-7", "Lesão", [Envolvido(nome="Desconhecido", tipo=TipoEnvolvido.SUSPEITO)], metros_ao_norte=5000)

    assert await _conexoes(pivo, cand) == []


async def test_naturezas_afins_pela_familia() -> None:
    pivo = _validada("P-8", "Roubo a Transeunte", [Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)])
    cand = _validada("C-8", "Extorsão", [Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)], metros_ao_norte=100)

    [conexao] = await _conexoes(pivo, cand)

    assert conexao.motivo_conexao.startswith("Naturezas criminais afins: Roubo a Transeunte e Extorsão")
    assert conexao.pontuacao_relevancia == 20 + 25 + 25
