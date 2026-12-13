import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/medidas/application/dependencias.dart';
import 'package:sgopi_mobile/features/medidas/application/medidas.dart';
import 'package:sgopi_mobile/features/medidas/data/repositorio_medidas_http.dart';
import 'package:sgopi_mobile/features/medidas/domain/medida.dart';

import '../../fakes/adaptador_http_fake.dart';
import '../../fakes/container.dart';
import '../../fakes/exemplos.dart';

DadosConcessao _dados({
  String? vitima = 'e-1',
  String? agressor = 'e-2',
  Set<TipoRestricao> tipos = const {TipoRestricao.proibicaoDeContato},
  int? prazo = 90,
  int? distancia,
  String? condicoes,
  DateTime? inicio,
}) => DadosConcessao(
  ocorrenciaId: 'oc-1',
  vitimaId: vitima,
  agressorId: agressor,
  tipos: tipos,
  prazoDias: prazo,
  distanciaMinimaMetros: distancia,
  condicoes: condicoes,
  dataInicio: inicio,
);

void main() {
  group('domínio', () {
    test('a concessão espelha as regras de MedidaProtetiva.conceder', () {
      expect(_dados().validar(), isEmpty);
      expect(_dados(agressor: 'e-1').validar(), {ErroMedida.vitimaIgualAgressor});
      expect(_dados(tipos: const {}).validar(), {ErroMedida.semRestricao});
      expect(_dados(prazo: 0).validar(), {ErroMedida.prazoInvalido});
      expect(_dados(prazo: prazoMaximoDias + 1).validar(), {ErroMedida.prazoInvalido});
      expect(_dados(prazo: null).validar(), {ErroMedida.prazoInvalido});
      expect(_dados(distancia: 9).validar(), {ErroMedida.distanciaInvalida});
      expect(_dados(distancia: 50001).validar(), {ErroMedida.distanciaInvalida});
      expect(_dados(condicoes: 'a' * 2001).validar(), {ErroMedida.condicoesLongas});
      expect(_dados(vitima: null, agressor: null).validar(), {
        ErroMedida.semVitima,
        ErroMedida.semAgressor,
      });
    });

    test('vigente é ATIVA ou RENOVADA e o alerta vale nos 3 últimos dias', () {
      expect(StatusMedida.values.where((s) => s.vigente), [
        StatusMedida.ativa,
        StatusMedida.renovada,
      ]);
      MedidaProtetiva medida(int dias, String status) =>
          _medida(diasRestantes: dias, status: status);
      expect(medida(3, 'ATIVA').venceEmBreve, isTrue);
      expect(medida(4, 'ATIVA').venceEmBreve, isFalse);
      expect(medida(1, 'REVOGADA').venceEmBreve, isFalse);
      expect(() => TipoRestricao.deCodigo('TORNOZELEIRA'), throwsFormatException);
    });
  });

  group('RepositorioMedidasHttp', () {
    late AdaptadorHttpFake adaptador;
    late RepositorioMedidasHttp repositorio;

    setUp(() {
      adaptador = AdaptadorHttpFake();
      repositorio = RepositorioMedidasHttp(dioDeTeste(adaptador));
    });

    test('listar lê datas sem hora, tipos e distância', () async {
      adaptador.responder(
        RespostaFake(200, {
          'itens': [medidaJson()],
          'total': 1,
          'offset': 0,
          'limit': 100,
        }),
      );
      final pagina = await repositorio.listar(
        {StatusMedida.ativa, StatusMedida.renovada},
        limite: 100,
        deslocamento: 0,
      );
      final uri = adaptador.ultima.uri;
      expect(uri.path, '/v1/medidas-protetivas');
      expect(uri.queryParametersAll['status'], unorderedEquals(['ATIVA', 'RENOVADA']));
      final m = pagina.itens.single;
      expect(m.numero, 'MPU-2026-000001');
      expect(m.tipos, [TipoRestricao.proibicaoDeContato, TipoRestricao.limiteDistanciaMetros]);
      expect(m.dataInicio, DateTime(2026, 10, 23));
      expect(m.dataVencimento, DateTime(2027, 1, 21));
      expect(m.distanciaMinimaMetros, 300);
      expect(m.condicoes, isNull);
    });

    test('conceder envia o dia de início em yyyy-MM-dd e omite opcionais vazios', () async {
      adaptador
        ..responder(RespostaFake(201, medidaJson()))
        ..responder(RespostaFake(201, medidaJson()));
      await repositorio.conceder(
        _dados(
          tipos: const {TipoRestricao.limiteDistanciaMetros},
          distancia: 200,
          condicoes: '  Não frequentar a escola da vítima  ',
          inicio: DateTime(2026, 12, 6, 23, 30),
        ),
      );
      expect(adaptador.ultima.method, 'POST');
      expect(adaptador.ultima.data, {
        'ocorrencia_id': 'oc-1',
        'vitima_id': 'e-1',
        'agressor_id': 'e-2',
        'tipos_restricao': ['LIMITE_DISTANCIA_METROS'],
        'prazo_dias': 90,
        'data_inicio': '2026-12-06',
        'distancia_minima_metros': 200,
        'condicoes_especificas': 'Não frequentar a escola da vítima',
      });
      await repositorio.conceder(_dados(condicoes: '   '));
      expect(
        (adaptador.ultima.data as Map).keys,
        unorderedEquals([
          'ocorrencia_id',
          'vitima_id',
          'agressor_id',
          'tipos_restricao',
          'prazo_dias',
        ]),
      );
    });

    test('renovar e revogar usam as rotas do backend', () async {
      adaptador
        ..responder(RespostaFake(200, medidaJson(status: 'RENOVADA')))
        ..responder(RespostaFake(200, medidaJson(status: 'REVOGADA')));
      final renovada = await repositorio.renovar('mp-1', 30, 'Agressor voltou a ameaçar');
      expect(adaptador.ultima.path, '/v1/medidas-protetivas/mp-1/renovar');
      expect(adaptador.ultima.data, {
        'dias_adicionais': 30,
        'justificativa': 'Agressor voltou a ameaçar',
      });
      expect(renovada.status, StatusMedida.renovada);
      await repositorio.revogar('mp-1', 'Decisão judicial de revogação');
      expect(adaptador.ultima.path, '/v1/medidas-protetivas/mp-1/revogar');
      expect(adaptador.ultima.data, {'motivo': 'Decisão judicial de revogação'});
    });

    test('medida que não está vigente chega como conflito', () async {
      adaptador.responder(
        const RespostaFake(409, {
          'detail': 'A medida não está vigente.',
          'code': 'medida.transicao_invalida',
          'request_id': 'r',
        }),
      );
      await expectLater(
        repositorio.revogar('mp-1', 'Motivo qualquer'),
        throwsA(isA<Falha>().having((f) => f.tipo, 'tipo', TipoFalha.conflito)),
      );
    });
  });

  group('aplicação', () {
    test('renovar e revogar validam antes da rede e trocam o item na lista', () async {
      final dubles = Dubles()
        ..medidas.guardar(medidaJson())
        ..medidas.guardar(medidaJson(id: 'mp-2', numero: 'MPU-2026-000002'));
      final c = dubles.container();
      c.listen(medidasProvider, (_, _) {});
      await c.read(medidasProvider.future);
      final controlador = c.read(medidasProvider.notifier);

      await expectLater(
        controlador.renovar('mp-1', 0, 'curta'),
        throwsA(
          isA<MedidaInvalida>().having((e) => e.erros, 'erros', {
            ErroMedida.diasAdicionaisInvalidos,
            ErroMedida.textoCurto,
          }),
        ),
      );
      expect(dubles.medidas.renovacoes, isEmpty);

      await controlador.renovar('mp-1', 30, '  Agressor voltou a ameaçar  ');
      expect(dubles.medidas.renovacoes.single, ('mp-1', 30, 'Agressor voltou a ameaçar'));
      expect(controlador.medida('mp-1')!.status, StatusMedida.renovada);

      await controlador.revogar('mp-2', 'Decisão judicial de revogação');
      expect(controlador.medida('mp-2')!.status, StatusMedida.revogada);
      expect(c.read(medidasProvider).value, hasLength(2));
      expect(dubles.medidas.listagens, 1);
    });

    test('conceder recusa dados inválidos sem chamar o backend', () async {
      final dubles = Dubles();
      final c = dubles.container();
      expect(
        () => c.read(concederMedidaProvider).executar(_dados(agressor: 'e-1')),
        throwsA(isA<MedidaInvalida>()),
      );
      expect(dubles.medidas.concessoes, isEmpty);
    });
  });
}

MedidaProtetiva _medida({required int diasRestantes, required String status}) => MedidaProtetiva(
  id: 'mp-1',
  numero: 'MPU-2026-000001',
  ocorrenciaId: 'oc-1',
  vitimaId: 'e-1',
  agressorId: 'e-2',
  tipos: const [TipoRestricao.outra],
  dataInicio: DateTime(2026),
  prazoDias: 90,
  dataVencimento: DateTime(2026, 4),
  diasRestantes: diasRestantes,
  status: StatusMedida.deCodigo(status),
  criadaEm: agora,
);
