import 'dart:math';

import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../painel/domain/viatura.dart';

/// Cabeçalho aceito pelas rotas de telemetria (`backend/src/adapters/inbound/http/v1/viaturas_router.py`).
const cabecalhoCredencialDispositivo = 'X-Credencial-Dispositivo';

/// Chave de erro lançada pelo backend quando o relógio do aparelho diverge mais de ±60 s
/// (`backend/src/domain/viatura/entity.py`).
const chaveTimestampForaJanela = 'telemetria.timestamp_fora_da_janela';

/// Política de envio contínuo do modo terminal: a cada 5 s se deslocou >= 10 m,
/// ou a cada 20 s mesmo parado, para o sinal nunca vencer a janela de 60 s.
const intervaloMinimoEnvioTelemetria = Duration(seconds: 5);
const distanciaMinimaEnvioMetros = 10.0;
const intervaloMaximoEnvioTelemetria = Duration(seconds: 20);

const _raioTerraMetros = 6371000.0;

/// Identidade persistida no aparelho quando ele opera como terminal de uma viatura.
final class ConfiguracaoTerminal {
  const ConfiguracaoTerminal({
    required this.viaturaId,
    required this.prefixo,
    required this.placa,
    required this.credencial,
  });

  final String viaturaId;
  final String prefixo;
  final String placa;
  final String credencial;
}

/// Destino entregue pela rota `GET /v1/telemetria/ordem-ativa` (UC02, passo 8 / D1).
final class OrdemAtivaTerminal {
  const OrdemAtivaTerminal({
    required this.ordemId,
    required this.numeroOrdem,
    required this.ocorrenciaId,
    required this.numeroProtocolo,
    required this.natureza,
    required this.localizacao,
    required this.coordenada,
    required this.prioridade,
    required this.apoio,
    required this.criadaEm,
    this.observacoes,
  });

  final String ordemId;
  final String numeroOrdem;
  final String ocorrenciaId;
  final String numeroProtocolo;
  final String natureza;
  final String localizacao;
  final Coordenada coordenada;
  final PrioridadeOcorrencia prioridade;
  final String? observacoes;
  final bool apoio;
  final DateTime criadaEm;
}

/// Eventos de mudança de situação detectados na resposta do `POST /v1/telemetria/posicoes`.
enum EventoSituacaoTerminal { despachada, chegouAoLocal, atendimentoEncerrado }

/// Distância em metros entre duas coordenadas (fórmula de Haversine).
double distanciaMetros(Coordenada a, Coordenada b) {
  final dLat = _radianos(b.latitude - a.latitude);
  final dLon = _radianos(b.longitude - a.longitude);
  final lat1 = _radianos(a.latitude);
  final lat2 = _radianos(b.latitude);
  final h = pow(sin(dLat / 2), 2) + cos(lat1) * cos(lat2) * pow(sin(dLon / 2), 2);
  return 2 * _raioTerraMetros * asin(sqrt(h.clamp(0.0, 1.0)));
}

double _radianos(double graus) => graus * pi / 180.0;

/// Decide se a nova leitura de GPS deve ser transmitida ao backend agora.
bool deveEnviarPosicao({
  required Coordenada? ultimaEnviada,
  required DateTime? ultimoEnvioEm,
  required Coordenada atual,
  required DateTime agora,
}) {
  if (ultimaEnviada == null || ultimoEnvioEm == null) return true;
  final decorrido = agora.difference(ultimoEnvioEm);
  if (decorrido >= intervaloMaximoEnvioTelemetria) return true;
  if (decorrido < intervaloMinimoEnvioTelemetria) return false;
  return distanciaMetros(ultimaEnviada, atual) >= distanciaMinimaEnvioMetros;
}

/// Identifica transições relevantes para alertar a guarnição no terminal.
EventoSituacaoTerminal? detectarTransicaoSituacao(
  SituacaoViatura? anterior,
  SituacaoViatura atual,
) {
  if (atual == SituacaoViatura.emDeslocamento && anterior != SituacaoViatura.emDeslocamento) {
    return EventoSituacaoTerminal.despachada;
  }
  if (atual == SituacaoViatura.operando && anterior != SituacaoViatura.operando) {
    return EventoSituacaoTerminal.chegouAoLocal;
  }
  if (atual == SituacaoViatura.disponivel &&
      (anterior == SituacaoViatura.emDeslocamento || anterior == SituacaoViatura.operando)) {
    return EventoSituacaoTerminal.atendimentoEncerrado;
  }
  return null;
}
