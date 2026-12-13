import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/inqueritos/application/dependencias.dart';
import 'package:sgopi_mobile/features/inqueritos/application/inqueritos.dart';
import 'package:sgopi_mobile/features/inqueritos/data/repositorio_inqueritos_http.dart';
import 'package:sgopi_mobile/features/inqueritos/domain/inquerito.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';

import '../../fakes/adaptador_http_fake.dart';
import '../../fakes/container.dart';
import '../../fakes/exemplos.dart';

final _ementa = 'a' * tamanhoMinimoTextoInquerito;

void main() {
  group('domínio', () {
    test('ementa e relatório aparados exigem de 10 caracteres ao máximo do backend', () {
      expect(validarEmenta('  curta   '), ErroInquerito.ementaCurta);
      expect(validarEmenta(' $_ementa '), isNull);
      expect(validarEmenta('a' * (tamanhoMaximoEmenta + 1)), ErroInquerito.ementaLonga);
      expect(validarRelatorio('curto'), ErroInquerito.relatorioCurto);
      expect(validarRelatorio('a' * (tamanhoMaximoRelatorio + 1)), ErroInquerito.relatorioLongo);
    });

    test('só o inquérito em andamento aceita alteração', () {
      expect(StatusInquerito.emAndamento.aceitaAlteracao, isTrue);
      expect(StatusInquerito.concluido.aceitaAlteracao, isFalse);
      expect(StatusInquerito.arquivado.aceitaAlteracao, isFalse);
      expect(() => StatusInquerito.deCodigo('SUSPENSO'), throwsFormatException);
    });
  });

  group('RepositorioInqueritosHttp', () {
    late AdaptadorHttpFake adaptador;
    late RepositorioInqueritosHttp repositorio;

    setUp(() {
      adaptador = AdaptadorHttpFake();
      repositorio = RepositorioInqueritosHttp(dioDeTeste(adaptador));
    });

    test('listar envia status repetido e lê as ocorrências vinculadas', () async {
      adaptador.responder(
        RespostaFake(200, {
          'itens': [
            inqueritoJson(ocorrencias: ['oc-1', 'oc-2']),
          ],
          'total': 1,
          'offset': 0,
          'limit': 100,
        }),
      );
      final pagina = await repositorio.listar(
        {StatusInquerito.emAndamento, StatusInquerito.concluido},
        limite: 100,
        deslocamento: 0,
      );
      final uri = adaptador.ultima.uri;
      expect(uri.path, '/v1/inqueritos');
      expect(uri.queryParametersAll['status'], unorderedEquals(['EM_ANDAMENTO', 'CONCLUIDO']));
      final inquerito = pagina.itens.single;
      expect(inquerito.numero, 'IP-2026-000001');
      expect(inquerito.status, StatusInquerito.emAndamento);
      expect(inquerito.dataAbertura, DateTime.utc(2026, 11, 20, 10));
      expect(inquerito.ocorrencias.map((o) => o.id), ['oc-1', 'oc-2']);
      expect(inquerito.ocorrencias.first.status, StatusOcorrencia.validada);

      adaptador.responder(
        const RespostaFake(200, {'itens': [], 'total': 0, 'offset': 0, 'limit': 100}),
      );
      await repositorio.listar(const {}, limite: 100, deslocamento: 0);
      expect(adaptador.ultima.uri.queryParameters.keys, unorderedEquals(['limit', 'offset']));
    });

    test('instaurar, vincular e concluir usam as rotas e corpos do backend', () async {
      adaptador
        ..responder(RespostaFake(201, inqueritoJson()))
        ..responder(RespostaFake(200, inqueritoJson()))
        ..responder(RespostaFake(200, inqueritoJson(status: 'CONCLUIDO', relatorio: 'Fim.')));
      await repositorio.instaurar('Ementa do caso', ['oc-1']);
      expect(adaptador.ultima.method, 'POST');
      expect(adaptador.ultima.path, '/v1/inqueritos');
      expect(adaptador.ultima.data, {
        'ementa': 'Ementa do caso',
        'ocorrencias_iniciais_ids': ['oc-1'],
      });
      await repositorio.vincular('iq-1', ['oc-2']);
      expect(adaptador.ultima.path, '/v1/inqueritos/iq-1/ocorrencias');
      expect(adaptador.ultima.data, {
        'ocorrencias_ids': ['oc-2'],
      });
      final concluido = await repositorio.concluir('iq-1', 'Relatório final do caso');
      expect(adaptador.ultima.path, '/v1/inqueritos/iq-1/concluir');
      expect(adaptador.ultima.data, {'relatorio_final': 'Relatório final do caso'});
      expect(concluido.relatorioFinal, 'Fim.');
      expect(concluido.concluidoEm, DateTime.utc(2026, 11, 22, 15));
    });

    test('ocorrência já vinculada a outro inquérito chega como conflito', () async {
      adaptador.responder(
        const RespostaFake(409, {
          'detail': 'A ocorrência já está vinculada a outro inquérito.',
          'code': 'ocorrencia.ja_vinculada',
          'request_id': 'r',
        }),
      );
      await expectLater(
        repositorio.vincular('iq-1', ['oc-9']),
        throwsA(isA<Falha>().having((f) => f.tipo, 'tipo', TipoFalha.conflito)),
      );
    });
  });

  group('aplicação', () {
    test('instaurar valida e apara a ementa antes da rede', () async {
      final dubles = Dubles();
      final c = dubles.container();
      final caso = c.read(instaurarInqueritoProvider);
      expect(
        () => caso.executar('curta', const []),
        throwsA(isA<InqueritoInvalido>().having((e) => e.erro, 'erro', ErroInquerito.ementaCurta)),
      );
      final inquerito = await caso.executar('  $_ementa  ', ['oc-1', 'oc-1']);
      final (ementa, ids) = dubles.inqueritos.instaurados.single;
      expect(ementa, _ementa);
      expect(ids, ['oc-1']);
      expect(inquerito.ocorrencias.single.id, 'oc-1');
    });

    test('o detalhe vincula só as ocorrências novas e conclui com o relatório', () async {
      final dubles = Dubles()..inqueritos.guardar(inqueritoJson());
      final c = dubles.container();
      final provider = detalheInqueritoProvider('iq-1');
      c.listen(provider, (_, _) {});
      await c.read(provider.future);

      await expectLater(
        c.read(provider.notifier).vincular(['oc-1']),
        throwsA(isA<InqueritoInvalido>()),
      );
      await c.read(provider.notifier).vincular(['oc-1', 'oc-2']);
      final (id, vinculadas) = dubles.inqueritos.vinculos.single;
      expect(id, 'iq-1');
      expect(vinculadas, ['oc-2']);
      expect(c.read(provider).value!.ocorrencias.map((o) => o.id), ['oc-1', 'oc-2']);

      await c.read(provider.notifier).concluir('  Relatório final do caso  ');
      expect(dubles.inqueritos.conclusoes.single, ('iq-1', 'Relatório final do caso'));
      expect(c.read(provider).value!.status, StatusInquerito.concluido);
    });

    test('o filtro da lista separa por status', () {
      expect(FiltroInqueritos.todos.status, isEmpty);
      expect(FiltroInqueritos.concluidos.status, {StatusInquerito.concluido});
    });
  });
}
