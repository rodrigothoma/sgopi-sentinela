import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/terminal/data/repositorio_terminal_http.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import '../../fakes/adaptador_http_fake.dart';
import '../../fakes/exemplos.dart';

void main() {
  const config = ConfiguracaoTerminal(
    viaturaId: 'vt-1',
    prefixo: 'VTR-01',
    placa: 'IXZ-1A23',
    credencial: 'hmac-secreta',
  );

  late AdaptadorHttpFake adaptadorAuth;
  late AdaptadorHttpFake adaptadorTelemetria;
  late RepositorioTerminalHttp repositorio;

  setUp(() {
    adaptadorAuth = AdaptadorHttpFake();
    adaptadorTelemetria = AdaptadorHttpFake();
    repositorio = RepositorioTerminalHttp(
      dioAutenticado: dioDeTeste(adaptadorAuth),
      dioTelemetria: dioDeTeste(adaptadorTelemetria),
    );
  });

  test('emitirCredencial usa o cliente autenticado', () async {
    adaptadorAuth.responder(
      const RespostaFake(200, {
        'viatura_id': 'vt-1',
        'credencial': 'hmac-nova',
        'cabecalho': cabecalhoCredencialDispositivo,
      }),
    );
    final credencial = await repositorio.emitirCredencial('vt-1');
    expect(credencial, 'hmac-nova');
    expect(adaptadorAuth.ultima.uri.path, '/v1/viaturas/vt-1/credencial-telemetria');
  });

  test('enviarPosicao manda X-Credencial-Dispositivo e lê a situação atualizada', () async {
    adaptadorTelemetria.responder(RespostaFake(200, viaturaJson(situacao: 'EM_DESLOCAMENTO')));
    final v = await repositorio.enviarPosicao(
      configuracao: config,
      coordenada: const Coordenada(latitude: -29.78, longitude: -55.79),
      registradaEm: agora,
    );
    expect(v.situacao, SituacaoViatura.emDeslocamento);
    expect(adaptadorTelemetria.ultima.headers[cabecalhoCredencialDispositivo], 'hmac-secreta');
    expect(adaptadorTelemetria.ultima.uri.path, '/v1/telemetria/posicoes');
  });

  test('obterOrdemAtiva retorna null em 204 e destino completo em 200', () async {
    adaptadorTelemetria
      ..responder(const RespostaFake(204, null))
      ..responder(
        const RespostaFake(200, {
          'ordem_id': 'od-1',
          'numero_ordem': 'OD-2026-000001',
          'ocorrencia_id': 'oc-1',
          'numero_protocolo': 'BO-2026-000123',
          'natureza': 'Roubo',
          'localizacao': 'Av. Brasil, 500',
          'latitude': -29.7833,
          'longitude': -55.7919,
          'prioridade': 'URGENTE',
          'observacoes': 'Atenção redobrada',
          'apoio': false,
          'criada_em': '2026-11-22T14:45:00+00:00',
        }),
      );

    expect(await repositorio.obterOrdemAtiva(config), isNull);
    final ordem = await repositorio.obterOrdemAtiva(config);
    expect(ordem, isNotNull);
    expect(ordem!.numeroProtocolo, 'BO-2026-000123');
    expect(ordem.prioridade, PrioridadeOcorrencia.urgente);
    expect(ordem.coordenada.latitude, -29.7833);
    expect(adaptadorTelemetria.ultima.headers[cabecalhoCredencialDispositivo], 'hmac-secreta');
  });
}
