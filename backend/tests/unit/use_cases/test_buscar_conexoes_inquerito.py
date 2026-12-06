"""Testes unitários: Motor avançado de busca e sugestão de conexões criminais para inquéritos policiais."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import AreaRiscoOutput, InterfaceCalcularAreasRisco
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases.inquerito.buscar_conexoes import BuscarConexoesOcorrencia
from domain.ocorrencia.apreensao import EstadoConservacao, ItemApreendido, TipoItemApreendido
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipificacaoPenal, TipoEnvolvido
from domain.shared.exceptions import AcessoNegadoError
from domain.shared.geo import Coordenada
from domain.usuario.entity import Papel


class FakeRepoOcorrencia(RepositorioOcorrencia):
    def __init__(self, itens: list[Ocorrencia] | None = None) -> None:
        self.itens: list[Ocorrencia] = list(itens or [])

    async def salvar(self, ocorrencia: Ocorrencia) -> None:
        self.itens.append(ocorrencia)

    async def buscar_por_id(self, ocorrencia_id) -> Ocorrencia | None:
        for o in self.itens:
            if o.id == ocorrencia_id:
                return o
        return None

    async def buscar_por_protocolo(self, numero_protocolo) -> Ocorrencia | None:
        for o in self.itens:
            if o.numero_protocolo == numero_protocolo:
                return o
        return None

    async def buscar_por_chave_autenticidade(self, chave) -> Ocorrencia | None:
        return None

    async def buscar_por_hash_narrativa(self, hash_narrativa) -> Ocorrencia | None:
        return None

    async def listar(self, filtro) -> list[Ocorrencia]:
        return [o for o in self.itens if o.status in (filtro.status or (o.status,))]

    async def contar(self, filtro) -> int:
        return len(self.itens)

    async def lacre_em_uso(self, numero_lacre) -> bool:
        return False


class FakeAreasRiscoUC(InterfaceCalcularAreasRisco):
    def __init__(self, areas: list[AreaRiscoOutput] | None = None) -> None:
        self.areas = areas or []

    async def executar(self, dias: int = 7) -> list[AreaRiscoOutput]:
        return self.areas


def _area_risco(*, protocolos: list[str], latitude: float, longitude: float, raio_metros: float) -> AreaRiscoOutput:
    return AreaRiscoOutput(
        id="area-1",
        nome="Zona Comercial Centro",
        latitude=latitude,
        longitude=longitude,
        raio_metros=raio_metros,
        nivel_risco="CRITICA",
        total_ocorrencias=len(protocolos),
        total_24h=len(protocolos),
        naturezas_predominantes=["Roubo"],
        protocolos=protocolos,
    )


def criar_ocorrencia_validada(
    *,
    protocolo: str,
    natureza: str = "Roubo a Transeunte",
    envolvidos: list[Envolvido] | None = None,
    tipificacoes: list[TipificacaoPenal] | None = None,
    itens_apreendidos: list[ItemApreendido] | None = None,
    lat: float = -29.7845,
    lon: float = -55.7912,
    horas_atras: int = 2,
    data_hora_fato_custom: datetime | None = None,
) -> Ocorrencia:
    agora = datetime(2026, 10, 5, 12, 0, 0, tzinfo=timezone.utc)
    oc = Ocorrencia.registrar(
        numero_protocolo=protocolo,
        agente_policial_id=uuid4(),
        natureza=natureza,
        descricao="Descrição dos fatos para apuração formal da ocorrência policial.",
        data_hora_fato=data_hora_fato_custom or (agora - timedelta(hours=horas_atras)),
        envolvidos=envolvidos or [Envolvido(nome="Vítima Genérica", tipo=TipoEnvolvido.VITIMA)],
        tipificacoes=tipificacoes or [],
        itens_apreendidos=itens_apreendidos or [],
        localizacao="Rua dos Andradas, 100, Alegrete",
        coordenada=Coordenada(lat, lon),
        agora=agora - timedelta(hours=horas_atras),
    )
    # Valida a ocorrência para torná-la elegível a inquérito
    oc.validar(delegado_id=uuid4(), em=agora, despacho="Validada formalmente pelo delegado")
    return oc


@pytest.fixture
def ator_delegado() -> Ator:
    return Ator(id=uuid4(), papel=Papel.DELEGADO, login="delegado.teste")


@pytest.mark.asyncio
async def test_conexao_mesmo_suspeito_com_formatacao_diferente_cpf(ator_delegado):
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000001",
        natureza="Roubo a Transeunte",
        envolvidos=[
            Envolvido(nome="Carlos Eduardo", documento="123.456.789-00", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Mariana Alves", tipo=TipoEnvolvido.VITIMA),
        ],
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000002",
        natureza="Furto Qualificado",
        envolvidos=[
            Envolvido(nome="Carlos Eduardo", documento="12345678900", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Outra Vítima", tipo=TipoEnvolvido.VITIMA),
        ],
    )

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand])
    uc = BuscarConexoesOcorrencia(repo)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    assert len(conexoes) == 1
    assert conexoes[0].ocorrencia_id == oc_cand.id
    assert conexoes[0].numero_protocolo == "SGOPI-2026-000002"
    assert conexoes[0].pontuacao_relevancia >= 120
    assert "Mesmo suspeito identificado" in conexoes[0].motivo_conexao


@pytest.mark.asyncio
async def test_conexao_mesma_vitima_reiterada(ator_delegado):
    # Caso de violência doméstica repetida ou perseguição contra a mesma vítima
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000010",
        natureza="Violência Doméstica",
        envolvidos=[
            Envolvido(nome="Maria Aparecida", documento="555.444.333-22", tipo=TipoEnvolvido.VITIMA),
            Envolvido(nome="Agressor A", tipo=TipoEnvolvido.SUSPEITO),
        ],
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000011",
        natureza="Ameaça",
        envolvidos=[
            Envolvido(nome="Maria Aparecida", documento="55544433322", tipo=TipoEnvolvido.VITIMA),
            Envolvido(nome="Agressor B", tipo=TipoEnvolvido.SUSPEITO),
        ],
    )

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand])
    uc = BuscarConexoesOcorrencia(repo)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    assert len(conexoes) == 1
    assert conexoes[0].ocorrencia_id == oc_cand.id
    assert conexoes[0].pontuacao_relevancia >= 95
    assert "Mesma vítima identificada" in conexoes[0].motivo_conexao


@pytest.mark.asyncio
async def test_conexao_envolvido_cruzado_suspeito_vitima(ator_delegado):
    # Suspeito em uma ocorrência foi vítima na outra (indício de retaliação / acerto de contas)
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000020",
        natureza="Tentativa de Homicídio",
        envolvidos=[
            Envolvido(nome="João Pedro Lima", documento="777.888.999-00", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Vítima X", tipo=TipoEnvolvido.VITIMA),
        ],
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000021",
        natureza="Lesão Corporal",
        envolvidos=[
            Envolvido(nome="João Pedro Lima", documento="77788899900", tipo=TipoEnvolvido.VITIMA),
            Envolvido(nome="Outro Infrator", tipo=TipoEnvolvido.SUSPEITO),
        ],
    )

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand])
    uc = BuscarConexoesOcorrencia(repo)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    assert len(conexoes) == 1
    assert conexoes[0].ocorrencia_id == oc_cand.id
    assert conexoes[0].pontuacao_relevancia >= 110
    assert "Envolvido cruzado" in conexoes[0].motivo_conexao
    assert "possível retaliação ou disputa" in conexoes[0].motivo_conexao


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "area",
    [
        _area_risco(
            protocolos=["SGOPI-2026-000030", "SGOPI-2026-000031"],
            latitude=-29.7841,
            longitude=-29.7841,
            raio_metros=600,
        ),
        _area_risco(protocolos=[], latitude=-29.7841, longitude=-55.7911, raio_metros=600),
    ],
    ids=["pelos-protocolos", "pelo-raio"],
)
async def test_conexao_mesma_area_de_risco_tatico(ator_delegado, area):
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000030",
        natureza="Roubo a Transeunte",
        envolvidos=[Envolvido(nome="Vítima Primeira", tipo=TipoEnvolvido.VITIMA)],
        lat=-29.7840,
        lon=-55.7910,
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000031",
        natureza="Roubo a Estabelecimento Comercial",
        envolvidos=[Envolvido(nome="Vítima Segunda", tipo=TipoEnvolvido.VITIMA)],
        lat=-29.7842,
        lon=-55.7912,
    )

    areas_fake = FakeAreasRiscoUC([area])

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand])
    uc = BuscarConexoesOcorrencia(repo, caso_uso_areas_risco=areas_fake)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    assert len(conexoes) == 1
    assert conexoes[0].ocorrencia_id == oc_cand.id
    assert "Ambas ocorreram na mesma Área de Risco: Zona Comercial Centro" in conexoes[0].motivo_conexao
    assert conexoes[0].pontuacao_relevancia >= 50


@pytest.mark.asyncio
async def test_filtro_antiruido_distancia_pura_sem_vinculo_nao_sugere(ator_delegado):
    # Duas ocorrências próximas fisicamente (~1.2km) mas com naturezas e envolvidos completamente desconexos
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000040",
        natureza="Homicídio",
        envolvidos=[
            Envolvido(nome="Pessoa A", documento="111.111.111-11", tipo=TipoEnvolvido.VITIMA),
            Envolvido(nome="Suspeito Desconhecido", tipo=TipoEnvolvido.SUSPEITO),
        ],
        lat=-29.7800,
        lon=-55.7900,
        horas_atras=100,  # Fatos distantes no tempo (> 72h)
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000041",
        natureza="Estelionato Eletrônico",
        envolvidos=[
            Envolvido(nome="Pessoa B", documento="222.222.222-22", tipo=TipoEnvolvido.VITIMA),
        ],
        lat=-29.7890,
        lon=-55.7900,
        horas_atras=5,
    )

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand])
    uc = BuscarConexoesOcorrencia(repo)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    # Não deve sugerir falso positivo apenas por estar na mesma cidade/raio
    assert len(conexoes) == 0


@pytest.mark.asyncio
async def test_ordenacao_por_maior_relevancia(ator_delegado):
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000050",
        natureza="Roubo a Transeunte",
        envolvidos=[
            Envolvido(nome="Marcos Silveira", documento="333.444.555-66", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Vítima Pivô", tipo=TipoEnvolvido.VITIMA),
        ],
    )
    # Candidata 1: mesmo suspeito (score alto)
    oc_cand_suspeito = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000051",
        natureza="Roubo a Residência",
        envolvidos=[
            Envolvido(nome="Marcos Silveira", documento="33344455566", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Outra Vítima", tipo=TipoEnvolvido.VITIMA),
        ],
    )
    # Candidata 2: mesma natureza apenas (score mais baixo)
    oc_cand_natureza = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000052",
        natureza="Roubo a Transeunte",
        envolvidos=[
            Envolvido(nome="Outro Infrator", tipo=TipoEnvolvido.SUSPEITO),
            Envolvido(nome="Terceira Vítima", tipo=TipoEnvolvido.VITIMA),
        ],
        lat=-29.7846,
        lon=-55.7913,
        horas_atras=3,
    )

    repo = FakeRepoOcorrencia([oc_pivo, oc_cand_suspeito, oc_cand_natureza])
    uc = BuscarConexoesOcorrencia(repo)

    conexoes = await uc.executar(ator_delegado, oc_pivo.id)

    assert len(conexoes) >= 2
    # A primeira conexão deve ser a do mesmo suspeito (score significativamente mais alto)
    assert conexoes[0].ocorrencia_id == oc_cand_suspeito.id
    assert conexoes[0].pontuacao_relevancia > conexoes[1].pontuacao_relevancia


def criar_item(
    tipo: TipoItemApreendido, descricao: str, numero_serie: str | None = None
) -> ItemApreendido:
    return ItemApreendido(
        tipo=tipo,
        descricao=descricao,
        quantidade=1,
        estado_conservacao=EstadoConservacao.BOM,
        numero_lacre=f"LACRE-{uuid4().hex[:8]}",
        localizacao_deposito="Depósito Central",
        registrado_em=datetime(2026, 10, 5, 12, 0, 0, tzinfo=timezone.utc),
        registrado_por_id=uuid4(),
        numero_serie=numero_serie,
        marca="Taurus" if tipo is TipoItemApreendido.ARMA_DE_FOGO else None,
        calibre=".38" if tipo is TipoItemApreendido.ARMA_DE_FOGO else None,
    )


@pytest.mark.asyncio
async def test_conexao_mesma_tipificacao_penal(ator_delegado):
    tip = TipificacaoPenal(artigo=" Art. 157 CP ", descricao="Roubo")
    oc_pivo = criar_ocorrencia_validada(protocolo="SGOPI-2026-000060", natureza="Ameaça", tipificacoes=[tip])
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000061",
        natureza="Tráfico de Drogas",
        tipificacoes=[TipificacaoPenal(artigo="Art. 157 CP", descricao="Roubo majorado")],
        lat=-30.5,
        lon=-56.5,
    )

    conexoes = await BuscarConexoesOcorrencia(FakeRepoOcorrencia([oc_pivo, oc_cand])).executar(
        ator_delegado, oc_pivo.id
    )

    assert len(conexoes) == 1
    assert "Tipificação penal coincidente: Art. 157 CP" in conexoes[0].motivo_conexao


@pytest.mark.asyncio
async def test_conexao_mesma_placa_conta_uma_unica_vez(ator_delegado):
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000070",
        itens_apreendidos=[criar_item(TipoItemApreendido.VEICULO, "Gol prata", numero_serie="ABC-1D23")],
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000071",
        natureza="Furto de Veículo",
        itens_apreendidos=[criar_item(TipoItemApreendido.VEICULO, "VW Gol placa abc1d23 abandonado")],
        lat=-30.5,
        lon=-56.5,
    )

    conexoes = await BuscarConexoesOcorrencia(FakeRepoOcorrencia([oc_pivo, oc_cand])).executar(
        ator_delegado, oc_pivo.id
    )

    assert len(conexoes) == 1
    assert "Veículo com mesma placa envolvido: ABC1D23" in conexoes[0].motivo_conexao
    assert "mesmo número de série" not in conexoes[0].motivo_conexao


@pytest.mark.asyncio
async def test_conexao_arma_com_mesmo_numero_de_serie(ator_delegado):
    oc_pivo = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000080",
        natureza="Ameaça",
        itens_apreendidos=[criar_item(TipoItemApreendido.ARMA_DE_FOGO, "Revólver .38", numero_serie="kx-55021")],
    )
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000081",
        natureza="Tráfico de Drogas",
        itens_apreendidos=[criar_item(TipoItemApreendido.ARMA_DE_FOGO, "Revólver", numero_serie="KX55021")],
        lat=-30.5,
        lon=-56.5,
    )

    conexoes = await BuscarConexoesOcorrencia(FakeRepoOcorrencia([oc_pivo, oc_cand])).executar(
        ator_delegado, oc_pivo.id
    )

    assert len(conexoes) == 1
    assert "Item/Arma com mesmo número de série: KX55021" in conexoes[0].motivo_conexao


@pytest.mark.asyncio
async def test_correlacao_temporal_com_datas_sem_fuso(ator_delegado):
    oc_pivo = criar_ocorrencia_validada(protocolo="SGOPI-2026-000090", natureza="Furto")
    oc_cand = criar_ocorrencia_validada(
        protocolo="SGOPI-2026-000091",
        natureza="Furto",
        lat=-30.5,
        lon=-56.5,
    )
    # Persistências legadas podem devolver datetime sem tzinfo
    oc_cand.data_hora_fato = oc_pivo.data_hora_fato.replace(tzinfo=None) - timedelta(hours=5)

    conexoes = await BuscarConexoesOcorrencia(FakeRepoOcorrencia([oc_pivo, oc_cand])).executar(
        ator_delegado, oc_pivo.id
    )

    assert len(conexoes) == 1
    assert "mesmo intervalo de 24h (5h de diferença)" in conexoes[0].motivo_conexao


@pytest.mark.parametrize("papel", [Papel.AGENTE, Papel.ESCRIVAO, Papel.PERITO])
async def test_conexoes_exigem_papel_de_consulta_de_inquerito(papel):
    uc = BuscarConexoesOcorrencia(FakeRepoOcorrencia())

    with pytest.raises(AcessoNegadoError):
        await uc.executar(Ator(id=uuid4(), papel=papel, login="sem.acesso"), uuid4())
