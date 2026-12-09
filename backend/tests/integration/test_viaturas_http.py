"""Integração HTTP: frota, telemetria e simulador (RF02)."""
import asyncio
from datetime import UTC, datetime, timedelta

from tests.integration.helpers import auth


async def _cadastrar(client, h, prefixo="VTR-01", placa="IAB1A23"):
    r = await client.post("/v1/viaturas", json={"prefixo": prefixo, "placa": placa}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


async def test_cadastro_duplicado_409_e_listagem(client):
    ho = await auth(client, "operador")
    v = await _cadastrar(client, ho)
    assert v["situacao"] == "DISPONIVEL" and v["sinal"] == "SEM_POSICAO"
    r = await client.post("/v1/viaturas", json={"prefixo": "vtr-01", "placa": "XXX0000"}, headers=ho)
    assert r.status_code == 409 and r.json()["code"] == "viatura.prefixo_duplicado"
    r = await client.get("/v1/viaturas", headers=await auth(client, "agente"))
    assert r.status_code == 200 and [x["prefixo"] for x in r.json()] == ["VTR-01"]
    r = await client.post("/v1/viaturas", json={"prefixo": "VTR-02", "placa": "YYY0000"}, headers=await auth(client, "agente"))
    assert r.status_code == 403


async def test_situacao_manual(client):
    ho = await auth(client, "operador")
    v = await _cadastrar(client, ho)
    r = await client.patch(f"/v1/viaturas/{v['id']}/situacao", json={"situacao": "INDISPONIVEL"}, headers=ho)
    assert r.status_code == 200 and r.json()["situacao"] == "INDISPONIVEL"
    r = await client.patch(f"/v1/viaturas/{v['id']}/situacao", json={"situacao": "OPERANDO"}, headers=ho)
    assert r.status_code == 422 and r.json()["code"] == "viatura.situacao_manual_invalida"


async def test_telemetria_aceita_dentro_da_janela_e_rejeita_fora(client):
    ho = await auth(client, "operador")
    v = await _cadastrar(client, ho)
    agora = datetime.now(UTC)
    r = await client.post("/v1/telemetria/posicoes", json={"viatura_id": v["id"], "latitude": -29.78, "longitude": -55.79, "registrada_em": agora.isoformat()}, headers=ho)
    assert r.status_code == 200 and r.json()["sinal"] == "OK"
    r = await client.post("/v1/telemetria/posicoes", json={"viatura_id": v["id"], "latitude": 0, "longitude": 0, "registrada_em": (agora - timedelta(minutes=5)).isoformat()}, headers=ho)
    assert r.status_code == 422 and r.json()["code"] == "telemetria.timestamp_fora_da_janela"
    r = await client.get("/v1/viaturas", headers=ho)
    assert r.json()[0]["latitude"] == -29.78  # posição anterior mantida


async def test_simulador_liga_desliga_via_api(app, client, session_factory):
    from infrastructure.di import get_simulador, montar_simulador

    sim = montar_simulador(
        session_factory, intervalo_segundos=0.02, semente=1, roteador_url=""
    )
    app.dependency_overrides[get_simulador] = lambda: sim
    ho = await auth(client, "operador")
    await _cadastrar(client, ho, "VTR-01", "AAA0001")
    await _cadastrar(client, ho, "VTR-02", "AAA0002")

    r = await client.get("/v1/simulador", headers=ho)
    assert r.json()["ligado"] is False
    r = await client.post("/v1/simulador/ligar", headers=ho)
    assert r.status_code == 200 and r.json()["ligado"] is True
    await asyncio.sleep(0.12)
    r = await client.post("/v1/simulador/desligar", headers=ho)
    assert r.json()["ligado"] is False and r.json()["ticks"] >= 2
    r = await client.get("/v1/viaturas", headers=ho)
    assert r.status_code == 200
    assert all(v["sinal"] == "OK" and v["latitude"] is not None for v in r.json())

    r = await client.post("/v1/simulador/ligar", headers=await auth(client, "agente"))
    assert r.status_code == 403


def _posicao(viatura_id: str) -> dict:
    return {"viatura_id": viatura_id, "latitude": -29.78, "longitude": -55.79, "registrada_em": datetime.now(UTC).isoformat()}


async def test_rastreador_envia_so_a_propria_viatura(app, client):
    """N12: a credencial do dispositivo é presa à viatura e dispensa token humano."""
    from adapters.outbound.seguranca.credencial_dispositivo_hmac import CredencialDispositivoHMAC
    from infrastructure.di import get_credencial_dispositivo

    app.dependency_overrides[get_credencial_dispositivo] = lambda: CredencialDispositivoHMAC("segredo-de-teste")
    ho = await auth(client, "operador")
    v1, v2 = await _cadastrar(client, ho), await _cadastrar(client, ho, "VTR-02", "IAB1A24")
    emitida = await client.post(f"/v1/viaturas/{v1['id']}/credencial-telemetria", headers=ho)
    assert emitida.status_code == 200
    cabecalho = {emitida.json()["cabecalho"]: emitida.json()["credencial"]}

    assert (await client.post("/v1/telemetria/posicoes", json=_posicao(v1["id"]), headers=cabecalho)).status_code == 200
    assert (await client.post("/v1/telemetria/posicoes", json=_posicao(v2["id"]), headers=cabecalho)).status_code == 401
    assert (await client.post("/v1/telemetria/posicoes", json=_posicao(v1["id"]))).status_code == 401
    agente = await auth(client, "agente")
    assert (await client.post(f"/v1/viaturas/{v1['id']}/credencial-telemetria", headers=agente)).status_code == 403


async def test_em_producao_token_humano_nao_envia_posicao(client, monkeypatch):
    from infrastructure.config.settings import settings

    ho = await auth(client, "operador")
    v = await _cadastrar(client, ho)
    monkeypatch.setattr(settings, "app_env", "production")
    r = await client.post("/v1/telemetria/posicoes", json=_posicao(v["id"]), headers=ho)
    assert r.status_code == 403 and r.json()["code"] == "telemetria.exige_dispositivo"
    r = await client.post("/v1/simulador/ligar", headers=ho)
    assert r.status_code == 403 and r.json()["code"] == "simulador.desabilitado_em_producao"


async def test_crud_responsavel_versao_e_exclusao_logica(client, session) -> None:
    from uuid import UUID

    from infrastructure.database.models import ViaturaModel

    h = await auth(client, "operador")
    r = await client.post("/v1/viaturas", json={"prefixo": "VTR-10", "placa": "ABC1D23", "responsavel": " Ana Souza "}, headers=h)
    assert r.status_code == 201
    v = r.json()
    assert v.get("responsavel") == "Ana Souza"
    url = f"/v1/viaturas/{v['id']}"
    dados = {"prefixo": "VTR-11", "placa": "DEF4G56", "responsavel": None, "versao": v["versao"]}
    r = await client.patch(url, json=dados, headers=h)
    assert r.status_code == 200, r.text
    novo = r.json()
    assert novo["prefixo"] == "VTR-11" and novo["responsavel"] is None
    assert novo["versao"] == v["versao"] + 1
    assert (await client.patch(url, json=dados, headers=h)).status_code == 409
    assert (await client.delete(url, params={"versao": v["versao"]}, headers=h)).status_code == 409
    assert (await client.delete(url, params={"versao": novo["versao"]}, headers=h)).status_code == 204
    assert (await client.get("/v1/viaturas", headers=h)).json() == []
    model = await session.get(ViaturaModel, UUID(v["id"]), populate_existing=True)
    assert model is not None and model.ativo is False
    assert (await client.patch(url + "/situacao", json={"situacao": "DISPONIVEL"}, headers=h)).status_code == 404


async def test_editar_viatura_recusa_duplicidade_e_agente(client) -> None:
    h = await auth(client, "operador")
    v = await _cadastrar(client, h)
    await _cadastrar(client, h, "VTR-02", "ZZZ9999")
    url = f"/v1/viaturas/{v['id']}"
    dados = {"prefixo": "VTR-02", "placa": v["placa"], "versao": v["versao"]}
    assert (await client.patch(url, json=dados, headers=h)).status_code == 409
    dados["prefixo"] = v["prefixo"]
    dados["placa"] = "ZZZ9999"
    assert (await client.patch(url, json=dados, headers=h)).status_code == 409
    ha = await auth(client, "agente")
    assert (await client.patch(url, json=dados, headers=ha)).status_code == 403
    assert (await client.delete(url, params={"versao": v["versao"]}, headers=ha)).status_code == 403


async def test_indicadores_nao_contam_viatura_excluida(session) -> None:
    from adapters.outbound.persistence.indicadores_sqlalchemy import IndicadoresSQLAlchemy
    from infrastructure.database.models import ViaturaModel

    session.add_all([
        ViaturaModel(prefixo="ATIVA", placa="ABC1234", situacao="DISPONIVEL", ativo=True),
        ViaturaModel(prefixo="EXCLUIDA", placa="DEF5678", situacao="INDISPONIVEL", ativo=False),
    ])
    await session.flush()
    assert await IndicadoresSQLAlchemy(session).viaturas_por_situacao() == {"DISPONIVEL": 1}


async def test_terminal_consulta_ordem_ativa_com_credencial_dispositivo(app, client) -> None:
    """D1 (UC02, passo 8): o terminal lê o destino da própria ordem ativa sem token humano."""
    from adapters.outbound.seguranca.credencial_dispositivo_hmac import CredencialDispositivoHMAC
    from infrastructure.di import get_credencial_dispositivo
    from tests.integration.helpers import registrar

    app.dependency_overrides[get_credencial_dispositivo] = lambda: CredencialDispositivoHMAC("segredo-de-teste")
    ho = await auth(client, "operador")
    ha = await auth(client, "agente")
    hd = await auth(client, "delegado")

    v1 = await _cadastrar(client, ho, "VTR-01", "IAB1A23")
    v2 = await _cadastrar(client, ho, "VTR-02", "IAB1A24")
    emitida = await client.post(f"/v1/viaturas/{v1['id']}/credencial-telemetria", headers=ho)
    assert emitida.status_code == 200
    cabecalho = {emitida.json()["cabecalho"]: emitida.json()["credencial"]}

    # Sem credencial ou credencial de outra viatura → 401
    assert (await client.get("/v1/telemetria/ordem-ativa", params={"viatura_id": v1["id"]})).status_code == 401
    assert (
        await client.get("/v1/telemetria/ordem-ativa", params={"viatura_id": v2["id"]}, headers=cabecalho)
    ).status_code == 401

    # Sem ordem ativa → 204
    r = await client.get("/v1/telemetria/ordem-ativa", params={"viatura_id": v1["id"]}, headers=cabecalho)
    assert r.status_code == 204

    # Registra, valida e despacha a viatura v1
    oc = await registrar(client, ha)
    assert (await client.post(f"/v1/ocorrencias/{oc['ocorrencia_id']}/validar", headers=hd)).status_code == 200
    desp = await client.post(
        "/v1/despachos",
        json={"ocorrencia_id": oc["ocorrencia_id"], "viatura_id": v1["id"], "observacoes": "Aproximar com cautela"},
        headers=ho,
    )
    assert desp.status_code == 201, desp.text

    # Agora o terminal recebe o destino completo
    r = await client.get("/v1/telemetria/ordem-ativa", params={"viatura_id": v1["id"]}, headers=cabecalho)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["numero_ordem"] == desp.json()["numero"]
    assert corpo["numero_protocolo"] == oc["numero_protocolo"]
    assert corpo["natureza"] == "Furto"
    assert corpo["localizacao"] == "Av. Brasil, 500 — Alegrete/RS"
    assert corpo["latitude"] == -29.7833
    assert corpo["longitude"] == -55.7919
    assert corpo["observacoes"] == "Aproximar com cautela"
    assert corpo["apoio"] is False
