"""Caracterização das áreas de risco (RF05 / UC05): o formato e os limiares que o mapa e o motor de conexões consomem."""
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from application.use_cases.inteligencia.calcular_areas_risco import CalcularAreasRiscoUseCase
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.geo import Coordenada
from tests.fakes.portas_fake import RelogioFake
from tests.fakes.repositorio_ocorrencia_fake import RepositorioOcorrenciaFake

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
CENTRO = Coordenada(-29.7845, -55.7912)
LONGE = Coordenada(-29.7600, -55.7500)  # ~4,8 km do CENTRO
_sequencia = iter(range(1, 10_000))


def _ocorrencia(coordenada: Coordenada, horas_atras: float, natureza: str = "Roubo") -> Ocorrencia:
    criada_em = AGORA - timedelta(hours=horas_atras)
    return Ocorrencia.registrar(
        agente_policial_id=uuid4(),
        natureza=natureza,
        descricao="Fato registrado para a caracterização das manchas criminais.",
        localizacao="Centro, Alegrete",
        coordenada=coordenada,
        data_hora_fato=criada_em - timedelta(minutes=30),
        numero_protocolo=f"SGOPI-2026-{next(_sequencia):06d}",
        agora=criada_em,
        envolvidos=[Envolvido(nome="Vítima", tipo=TipoEnvolvido.VITIMA)],
    )


def _perto(metros_ao_norte: float) -> Coordenada:
    return Coordenada(CENTRO.latitude + metros_ao_norte / 111_195, CENTRO.longitude)


async def _areas(*ocorrencias: Ocorrencia, dias: int = 7) -> list[dict]:
    repo = RepositorioOcorrenciaFake()
    for oc in ocorrencias:
        await repo.salvar(oc)
    return [asdict(a) for a in await CalcularAreasRiscoUseCase(repo, RelogioFake(AGORA)).executar(dias=dias)]


async def test_sem_ocorrencias_nao_ha_area() -> None:
    assert await _areas() == []


async def test_duas_no_periodo_fora_das_24h_nao_formam_area() -> None:
    assert await _areas(_ocorrencia(CENTRO, 30), _ocorrencia(_perto(100), 40)) == []


async def test_duas_em_24h_formam_area_alta_com_formato_completo() -> None:
    a, b = _ocorrencia(CENTRO, 1, "Furto"), _ocorrencia(_perto(200), 2, "Furto")

    areas = await _areas(a, b)

    assert len(areas) == 1
    area = areas[0]
    assert set(area) == {
        "id", "nome", "latitude", "longitude", "raio_metros", "nivel_risco",
        "total_ocorrencias", "total_24h", "naturezas_predominantes", "protocolos",
    }
    assert area["id"] == "area-risco-1"
    assert area["nome"] == "Zona Crítica 1 — Furto"
    assert area["nivel_risco"] == "ALTA"
    assert (area["total_ocorrencias"], area["total_24h"]) == (2, 2)
    assert sorted(area["protocolos"]) == sorted([a.numero_protocolo, b.numero_protocolo])
    assert area["latitude"] == round((a.coordenada.latitude + b.coordenada.latitude) / 2, 6)
    # Raio = maior distância ao centro (~100 m) + folga de 150 m, com piso de 350 m.
    assert area["raio_metros"] == 350.0


async def test_tres_no_periodo_formam_area_mesmo_fora_das_24h() -> None:
    areas = await _areas(_ocorrencia(CENTRO, 30), _ocorrencia(_perto(100), 40), _ocorrencia(_perto(200), 50))

    assert len(areas) == 1
    assert (areas[0]["nivel_risco"], areas[0]["total_24h"], areas[0]["total_ocorrencias"]) == ("ALTA", 0, 3)


async def test_tres_em_24h_tornam_a_area_critica() -> None:
    areas = await _areas(_ocorrencia(CENTRO, 1), _ocorrencia(_perto(100), 2), _ocorrencia(_perto(200), 3))

    assert areas[0]["nivel_risco"] == "CRITICA"


async def test_ocorrencia_alem_de_1200_m_da_semente_fica_fora_do_grupo() -> None:
    areas = await _areas(_ocorrencia(CENTRO, 1), _ocorrencia(_perto(1100), 2), _ocorrencia(_perto(1300), 3))

    assert len(areas) == 1
    assert areas[0]["total_ocorrencias"] == 2


async def test_ocorrencia_anterior_ao_periodo_e_ignorada() -> None:
    assert await _areas(_ocorrencia(CENTRO, 1), _ocorrencia(_perto(100), 24 * 8), dias=7) == []


async def test_raio_cresce_com_a_dispersao_e_respeita_o_teto() -> None:
    disperso = await _areas(_ocorrencia(_perto(-550), 1), _ocorrencia(_perto(550), 2))
    assert 690 < disperso[0]["raio_metros"] < 710  # ~550 m ao centro + 150 m de folga

    teto = await _areas(*[_ocorrencia(_perto(-1190 + i * 595), i + 1) for i in range(5)])
    assert teto[0]["raio_metros"] <= 1500.0


async def test_naturezas_predominantes_sao_as_tres_mais_frequentes() -> None:
    naturezas = ["Roubo", "Roubo", "Roubo", "Furto", "Furto", "Dano", "Ameaça"]
    areas = await _areas(*[_ocorrencia(_perto(i * 10), i + 1, n) for i, n in enumerate(naturezas)])

    assert areas[0]["naturezas_predominantes"][:2] == ["Roubo", "Furto"]
    assert len(areas[0]["naturezas_predominantes"]) == 3


async def test_areas_ordenadas_por_ocorrencias_em_24h_e_depois_pelo_total() -> None:
    longe = Coordenada(LONGE.latitude, LONGE.longitude)
    vizinho_longe = Coordenada(LONGE.latitude + 0.0005, LONGE.longitude)
    areas = await _areas(
        _ocorrencia(CENTRO, 30), _ocorrencia(_perto(50), 31), _ocorrencia(_perto(80), 32),
        _ocorrencia(longe, 1), _ocorrencia(vizinho_longe, 2),
    )

    assert [(a["total_24h"], a["total_ocorrencias"]) for a in areas] == [(2, 2), (0, 3)]


async def test_numeracao_conta_tambem_os_grupos_que_nao_viraram_area() -> None:
    isolada_recente = _ocorrencia(LONGE, 1)
    grupo = [_ocorrencia(CENTRO, 30), _ocorrencia(_perto(50), 31), _ocorrencia(_perto(80), 32)]

    [area] = await _areas(isolada_recente, *grupo)

    assert area["id"] == "area-risco-2"
    assert area["nome"].startswith("Zona Crítica 2 — ")
