from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import AlertaCriticidadeInput
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.use_cases.inteligencia.calcular_areas_risco import (
    CalcularAreasRisco,
    ConfirmarCienciaAlerta,
    EmitirAlertaCriticidade,
    calcular_distancia_metros,
)
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.shared.geo import Coordenada
from domain.usuario.entity import Papel
from tests.fakes.portas_fake import AuditoriaFake, UnidadeDeTrabalhoFake


class RelogioFixo(Relogio):
    def agora(self) -> datetime:
        return datetime(2026, 10, 3, 15, 0, 0, tzinfo=timezone.utc)


class RepoOcorrenciaFake(RepositorioOcorrencia):
    def __init__(self) -> None:
        self.itens = []

    async def salvar(self, ocorrencia):
        self.itens.append(ocorrencia)

    async def buscar_por_id(self, ocorrencia_id):
        return None

    async def buscar_por_protocolo(self, numero_protocolo):
        return None

    async def buscar_por_chave_autenticidade(self, chave):
        return None

    async def buscar_por_hash_narrativa(self, hash_narrativa):
        return None

    async def listar(self, filtro):
        return self.itens

    async def contar(self, filtro):
        return len(self.itens)

    async def lacre_em_uso(self, numero_lacre):
        return False


class RepoNotifFake(RepositorioNotificacao):
    def __init__(self) -> None:
        self.itens = {}

    async def registrar_leitura(self, notificacao_id, usuario_id, instante):
        return None

    async def salvar(self, notificacao):
        self.itens[str(notificacao.id)] = notificacao
        return notificacao

    async def obter_por_id(self, notificacao_id):
        return self.itens.get(str(notificacao_id))

    async def listar(self, **kwargs):
        return list(self.itens.values())

    async def contar_nao_lidas(self, **kwargs):
        return len(self.itens)

    async def marcar_todas_lidas(self, usuario_id, papel, instante):
        return len(self.itens)

    async def buscar_por_metadado(self, chave: str, valor: str, tipo: str | None = None) -> Notificacao | None:
        return next(
            (
                n
                for n in self.itens.values()
                if (tipo is None or n.tipo.value == tipo) and (n.metadados or {}).get(chave) == valor
            ),
            None,
        )


class PublicadorFake(PublicadorEventos):
    def __init__(self) -> None:
        self.eventos = []

    async def publicar(self, evento) -> None:
        self.eventos.append(evento)


def test_calcular_distancia_metros():
    # Coordenadas próximas (~500m) no centro de Porto Alegre / Alegrete
    dist = calcular_distancia_metros(-29.784, -55.791, -29.788, -55.791)
    assert 400 < dist < 500


@pytest.mark.asyncio
async def test_calcular_areas_risco_detecta_cluster_critico():
    rel = RelogioFixo()
    agora = rel.agora()
    repo_oc = RepoOcorrenciaFake()

    # Cria 3 ocorrências concentradas na mesma região nas últimas 24h
    lat_centro, lon_centro = -29.7845, -55.7912
    nomes = ["Maria Silva", "Joana Souza", "Carla Dias"]
    for i in range(3):
        oc = Ocorrencia.registrar(
            numero_protocolo=f"2026-00010{i}",
            agente_policial_id=uuid4(),
            natureza="Roubo a Pedestre",
            descricao="Roubo cometido com grave ameaça em via pública.",
            data_hora_fato=agora - timedelta(hours=2 * i + 1),
            envolvidos=[Envolvido(nome=nomes[i], tipo=TipoEnvolvido.VITIMA)],
            localizacao=f"Rua das Flores, {100 + i}, Centro, Alegrete",
            coordenada=Coordenada(latitude=lat_centro + (i * 0.001), longitude=lon_centro + (i * 0.001)),
            agora=agora - timedelta(hours=i + 1),
        )
        await repo_oc.salvar(oc)

    uc = CalcularAreasRisco(repo_oc, rel)
    areas = await uc.executar(dias=7)

    assert len(areas) == 1
    area = areas[0]
    assert area.nivel_risco == "CRITICA"
    assert area.total_24h == 3
    assert "Roubo a Pedestre" in area.naturezas_predominantes


@pytest.mark.asyncio
async def test_emitir_alerta_criticidade_e_confirmar_ciencia():
    rel = RelogioFixo()
    repo_notif = RepoNotifFake()
    porta_audit = AuditoriaFake()
    pub = PublicadorFake()

    ator = Ator(id=uuid4(), papel=Papel.SUPERVISOR, login="supervisor_geral")

    uc_emitir = EmitirAlertaCriticidade(repo_notif, porta_audit, pub, rel, UnidadeDeTrabalhoFake())
    uc_confirmar = ConfirmarCienciaAlerta(repo_notif, porta_audit, rel, UnidadeDeTrabalhoFake())

    res = await uc_emitir.executar(
        ator=ator,
        dados_alerta=AlertaCriticidadeInput(
            titulo="Zona Crítica Centro",
            mensagem="Concentração de roubos no centro.",
            area_risco_id="area-risco-1",
        ),
    )
    alerta_id = str(res.alerta_id)
    assert res.status == "EMITIDO"
    assert len(porta_audit.registros) == 1
    assert porta_audit.registros[0].operacao == "inteligencia.emitir_alerta"
    assert len(pub.eventos) == 1
    assert pub.eventos[0].dados["dados"]["area_risco_id"] == "area-risco-1"
    assert pub.eventos[0].dados["dados"]["nivel_criticidade"] == "CRITICA"

    # Confirma ciência (UC11)
    await uc_confirmar.executar(ator=ator, alerta_id=alerta_id)
    assert len(porta_audit.registros) == 2
    assert porta_audit.registros[1].operacao == "inteligencia.registrar_ciencia"

    notif = await repo_notif.obter_por_id(alerta_id)
    assert notif.lida is True


@pytest.mark.parametrize("alerta_id", ["nao-e-uuid", str(uuid4())], ids=["id-invalido", "id-inexistente"])
async def test_ciencia_de_alerta_inexistente_responde_com_chave_propria(alerta_id):
    uc = ConfirmarCienciaAlerta(RepoNotifFake(), AuditoriaFake(), RelogioFixo(), UnidadeDeTrabalhoFake())

    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await uc.executar(Ator(id=uuid4(), papel=Papel.SUPERVISOR, login="supervisor"), alerta_id)

    assert erro.value.chave == "inteligencia.alerta_nao_encontrado"


async def test_ciencia_recusa_alerta_destinado_a_outro_papel():
    """S-01: o id de um alerta para Delegados não serve para um Supervisor dar ciência (404, não vaza)."""
    repo_notif = RepoNotifFake()
    rel = RelogioFixo()
    emitir = EmitirAlertaCriticidade(repo_notif, AuditoriaFake(), PublicadorFake(), rel, UnidadeDeTrabalhoFake())
    supervisor = Ator(id=uuid4(), papel=Papel.SUPERVISOR, login="supervisor")
    res = await emitir.executar(
        ator=supervisor,
        dados_alerta=AlertaCriticidadeInput(
            titulo="Zona Crítica Norte",
            mensagem="Só para delegados.",
            area_risco_id="area-risco-2",
            papel_destinatario=Papel.DELEGADO.value,
        ),
    )
    auditoria = AuditoriaFake()
    uc = ConfirmarCienciaAlerta(repo_notif, auditoria, rel, UnidadeDeTrabalhoFake())

    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await uc.executar(supervisor, str(res.alerta_id))

    assert erro.value.chave == "inteligencia.alerta_nao_encontrado"
    assert (await repo_notif.obter_por_id(res.alerta_id)).lida is False
    assert auditoria.registros == []

    delegado = Ator(id=uuid4(), papel=Papel.DELEGADO, login="delegado")
    await uc.executar(delegado, str(res.alerta_id))
    assert (await repo_notif.obter_por_id(res.alerta_id)).lida is True


async def test_ciencia_recusa_notificacao_que_nao_e_alerta():
    """S-01: não dá para marcar como lida, por esta rota, a notificação pessoal de outro usuário."""
    repo_notif = RepoNotifFake()
    pessoal = Notificacao.criar(
        titulo="Ocorrência devolvida",
        mensagem="Corrija a narrativa.",
        tipo=TipoNotificacao.REVISAO_OCORRENCIA,
        prioridade=PrioridadeNotificacao.ALTA,
        usuario_id=uuid4(),
        instante=RelogioFixo().agora(),
    )
    salva = await repo_notif.salvar(pessoal)
    uc = ConfirmarCienciaAlerta(repo_notif, AuditoriaFake(), RelogioFixo(), UnidadeDeTrabalhoFake())

    with pytest.raises(EntidadeNaoEncontradaError):
        await uc.executar(Ator(id=uuid4(), papel=Papel.SUPERVISOR, login="supervisor"), str(salva.id))

    assert (await repo_notif.obter_por_id(salva.id)).lida is False
