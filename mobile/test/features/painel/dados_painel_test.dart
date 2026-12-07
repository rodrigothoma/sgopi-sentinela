import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/painel/data/repositorios_painel_http.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';

import '../../fakes/adaptador_http_fake.dart';
import '../../fakes/exemplos.dart';

void main() {
  late AdaptadorHttpFake adaptador;

  setUp(() => adaptador = AdaptadorHttpFake());

  group('RepositorioFrotaHttp', () {
    late RepositorioFrotaHttp repositorio;

    setUp(() => repositorio = RepositorioFrotaHttp(dioDeTeste(adaptador)));

    test('lista as viaturas ativas com posição, sinal e responsável', () async {
      adaptador.responder(
        RespostaFake(200, [
          viaturaJson(situacao: 'EM_DESLOCAMENTO'),
          viaturaJson(
            id: 'vt-2',
            latitude: null,
            longitude: null,
            registradaEm: null,
            sinal: 'SEM_POSICAO',
          ),
          viaturaJson(id: 'vt-3', ativo: false),
        ]),
      );
      final viaturas = await repositorio.listar();
      expect(adaptador.ultima.path, '/v1/viaturas');
      expect(viaturas.map((v) => v.id), ['vt-1', 'vt-2']);
      final v = viaturas.first;
      expect(v.situacao, SituacaoViatura.emDeslocamento);
      expect(v.posicao?.latitude, -29.7801);
      expect(v.posicaoRegistradaEm, DateTime.utc(2026, 11, 22, 14, 59, 50));
      expect(v.responsavel, 'Sd. Pereira');
      expect(viaturas.last.posicao, isNull);
      expect(viaturas.last.sinal, SinalGps.semPosicao);
    });

    test('alterar situação envia o código do backend', () async {
      adaptador.responder(RespostaFake(200, viaturaJson(situacao: 'INDISPONIVEL')));
      final v = await repositorio.alterarSituacao('vt-1', SituacaoViatura.indisponivel);
      expect(adaptador.ultima.method, 'PATCH');
      expect(adaptador.ultima.path, '/v1/viaturas/vt-1/situacao');
      expect(adaptador.ultima.data, {'situacao': 'INDISPONIVEL'});
      expect(v.situacao, SituacaoViatura.indisponivel);
    });
  });

  group('RepositorioDespachoHttp', () {
    late RepositorioDespachoHttp repositorio;

    setUp(() => repositorio = RepositorioDespachoHttp(dioDeTeste(adaptador)));

    test('sugestões trazem a distância e as disponíveis sem posição', () async {
      adaptador.responder(
        RespostaFake(200, {
          'ocorrencia_id': 'oc-1',
          'sugestoes': [
            {'viatura': viaturaJson(), 'distancia_km': 1.234},
          ],
          'sem_elegiveis': false,
          'disponiveis_sem_posicao': [
            viaturaJson(id: 'vt-9', latitude: null, longitude: null, registradaEm: null),
          ],
        }),
      );
      final s = await repositorio.sugestoes('oc-1');
      expect(adaptador.ultima.path, '/v1/ocorrencias/oc-1/sugestoes-viaturas');
      expect(s.sugestoes.single.distanciaKm, 1.234);
      expect(s.sugestoes.single.viatura.prefixo, 'VTR-01');
      expect(s.semElegiveis, isFalse);
      expect(s.disponiveisSemPosicao.single.id, 'vt-9');
    });

    test('despachar só envia observações quando há', () async {
      adaptador
        ..responder(RespostaFake(201, ordemJson()))
        ..responder(RespostaFake(201, ordemJson(id: 'od-2', apoio: true)));
      final ordem = await repositorio.despachar(ocorrenciaId: 'oc-1', viaturaId: 'vt-1');
      expect(adaptador.ultima.path, '/v1/despachos');
      expect(adaptador.ultima.data, {'ocorrencia_id': 'oc-1', 'viatura_id': 'vt-1'});
      expect(ordem.numero, 'OD-2026-000001');
      expect(ordem.apoio, isFalse);
      await repositorio.despachar(ocorrenciaId: 'oc-1', viaturaId: 'vt-2', observacoes: 'Apoio');
      expect(adaptador.ultima.data, {
        'ocorrencia_id': 'oc-1',
        'viatura_id': 'vt-2',
        'observacoes': 'Apoio',
      });
    });

    test('viatura já despachada por outra central chega como conflito', () async {
      adaptador.responder(
        const RespostaFake(409, {
          'detail': 'Viatura indisponível.',
          'code': 'despacho.viatura_indisponivel',
          'request_id': 'r',
        }),
      );
      await expectLater(
        repositorio.despachar(ocorrenciaId: 'oc-1', viaturaId: 'vt-1'),
        throwsA(isA<Falha>().having((f) => f.tipo, 'tipo', TipoFalha.conflito)),
      );
    });

    test('ordens ativas e encerramento usam as rotas do backend', () async {
      adaptador
        ..responder(RespostaFake(200, [ordemJson()]))
        ..responder(RespostaFake(200, detalheJson(status: 'ENCERRADA')));
      final ordens = await repositorio.ordensAtivas();
      expect(adaptador.ultima.path, '/v1/despachos');
      expect(adaptador.ultima.queryParameters, {'somente_ativas': true});
      expect(ordens.single.criadaEm, DateTime.utc(2026, 11, 22, 14, 45));
      await repositorio.encerrar('oc-1', 'Suspeito conduzido.');
      expect(adaptador.ultima.path, '/v1/ocorrencias/oc-1/encerrar');
      expect(adaptador.ultima.data, {'desfecho': 'Suspeito conduzido.'});
    });
  });
}
