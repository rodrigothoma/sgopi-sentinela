import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:riverpod/misc.dart' show Override;
import 'package:riverpod/riverpod.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/autenticacao/application/controlador_sessao.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/ocorrencias/data/ocorrencia_mapper.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/painel/application/casos_de_uso.dart';
import 'package:sgopi_mobile/features/painel/application/painel.dart';
import 'package:sgopi_mobile/features/painel/domain/despacho.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/tempo_real/application/conexao_tempo_real.dart';
import 'package:sgopi_mobile/features/tempo_real/domain/tempo_real.dart';

import '../../fakes/container.dart';
import '../../fakes/exemplos.dart';
import '../../fakes/fakes.dart';

String _evento(String tipo, [Map<String, Object?> dados = const {}]) =>
    jsonEncode({'tipo': tipo, 'ocorrido_em': '2026-11-22T15:00:00+00:00', 'dados': dados});

Future<void> _esperar([Duration tempo = Duration.zero]) => Future<void>.delayed(tempo);

void main() {
  group('casos de uso', () {
    late RepositorioDespachoFake despacho;
    late RepositorioFrotaFake frota;

    setUp(() {
      despacho = RepositorioDespachoFake();
      frota = RepositorioFrotaFake()..viaturas = [viaturaDe()];
    });

    test('despachar apara as observações e omite as vazias', () async {
      final caso = DespacharViatura(despacho);
      await caso.executar(ocorrenciaId: 'oc-1', viaturaId: 'vt-1', observacoes: '   ');
      await caso.executar(
        ocorrenciaId: 'oc-1',
        viaturaId: 'vt-2',
        observacoes: ' Entrar pela rua B ',
      );
      expect(despacho.despachos, [('oc-1', 'vt-1', null), ('oc-1', 'vt-2', 'Entrar pela rua B')]);
    });

    test('observações acima do limite são recusadas antes da rede', () {
      expect(
        () => DespacharViatura(despacho).executar(
          ocorrenciaId: 'oc-1',
          viaturaId: 'vt-1',
          observacoes: 'a' * (tamanhoMaximoObservacoes + 1),
        ),
        throwsA(isA<DespachoInvalido>()),
      );
      expect(despacho.despachos, isEmpty);
    });

    test('encerrar exige desfecho e envia aparado', () async {
      final caso = EncerrarAtendimento(despacho);
      expect(
        () => caso.executar('oc-1', '  '),
        throwsA(isA<DespachoInvalido>().having((e) => e.erro, 'erro', ErroDespacho.desfechoVazio)),
      );
      await caso.executar('oc-1', '  Suspeito conduzido.  ');
      expect(despacho.encerramentos, [('oc-1', 'Suspeito conduzido.')]);
    });

    test('disponibilidade só alterna viatura parada', () async {
      final caso = AlterarDisponibilidade(frota);
      final atualizada = await caso.executar(viaturaDe());
      expect(atualizada.situacao, SituacaoViatura.indisponivel);
      expect(
        () => caso.executar(viaturaDe(situacao: SituacaoViatura.emDeslocamento)),
        throwsA(isA<DespachoInvalido>()),
      );
      expect(frota.alteracoes, [('vt-1', SituacaoViatura.indisponivel)]);
    });
  });

  group('ControladorPainel', () {
    late Dubles d;

    setUp(() {
      d = Dubles()..armazenamento.sessao = sessaoDe(Papel.operadorCentral);
      d.frota.viaturas = [
        viaturaDe(),
        viaturaDe(id: 'vt-2', prefixo: 'VTR-02', situacao: SituacaoViatura.emDeslocamento),
      ];
      for (final (id, status) in [('oc-1', 'VALIDADA'), ('oc-2', 'EM_ATENDIMENTO')]) {
        d.ocorrencias.ocorrencias[id] = OcorrenciaMapper.detalheDeJson(
          detalheJson(id: id, status: status),
        );
      }
      d.despacho.ordens = [ordemDe(ocorrenciaId: 'oc-2', viaturaId: 'vt-2')];
    });

    Future<ProviderContainer> iniciar([List<Override> extras = const []]) async {
      final c = ProviderContainer.test(
        overrides: [...d.substituicoes, ...extras],
        retry: (_, _) => null,
      );
      await c.read(controladorSessaoProvider.future);
      c.listen(painelProvider, (_, _) {});
      await c.read(painelProvider.future);
      await _esperar();
      return c;
    }

    test('carrega viaturas, ocorrências do painel e ordens ativas', () async {
      final c = await iniciar();
      final estado = c.read(painelProvider).value!;
      expect(estado.viaturas, hasLength(2));
      expect(estado.ocorrencias.map((o) => o.id), unorderedEquals(['oc-1', 'oc-2']));
      expect(estado.emAtendimento, 1);
      expect(estado.ordemDaViatura('vt-2')?.ocorrenciaId, 'oc-2');
      final (filtro, limite, _) = d.ocorrencias.consultas.single;
      expect(filtro.status, {StatusOcorrencia.validada, StatusOcorrencia.emAtendimento});
      expect(limite, limiteOcorrenciasPainel);
      expect(d.tempoReal.tokens, ['jwt-OPERADOR_CENTRAL']);
    });

    test('posição recebida move a viatura e muda a situação', () async {
      final c = await iniciar();
      d.tempoReal.atual.receber(
        _evento('ViaturaSituacaoAlterada', {
          'viatura_id': 'vt-1',
          'prefixo': 'VTR-01',
          'situacao': 'EM_DESLOCAMENTO',
          'latitude': -29.79,
          'longitude': -55.80,
          'registrada_em': '2026-11-22T15:00:00+00:00',
        }),
      );
      await _esperar();
      final v = c.read(painelProvider).value!.viatura('vt-1')!;
      expect(v.situacao, SituacaoViatura.emDeslocamento);
      expect(v.posicao?.latitude, -29.79);
      expect(v.posicaoRegistradaEm, agora);
    });

    test('chegada ao local atualiza a viatura e gera o aviso', () async {
      final c = await iniciar();
      d.tempoReal.atual.receber(
        _evento('ViaturaChegouAoLocal', {
          'viatura_id': 'vt-2',
          'prefixo': 'VTR-02',
          'situacao': 'OPERANDO',
          'numero_protocolo': 'BO-2026-000123',
          'numero_ordem': 'OD-2026-000001',
        }),
      );
      await _esperar();
      final estado = c.read(painelProvider).value!;
      expect(estado.viatura('vt-2')!.situacao, SituacaoViatura.operando);
      expect(estado.ultimaChegada?.prefixo, 'VTR-02');
      expect(estado.ultimaChegada?.protocolo, 'BO-2026-000123');
      expect(estado.ultimaChegada?.numeroOrdem, 'OD-2026-000001');
    });

    test('viatura excluída sai e cadastro alterado recarrega a frota', () async {
      final c = await iniciar();
      d.tempoReal.atual.receber(_evento('ViaturaExcluida', {'viatura_id': 'vt-1'}));
      await _esperar();
      expect(c.read(painelProvider).value!.viaturas.map((v) => v.id), ['vt-2']);

      d.frota.viaturas = [...d.frota.viaturas, viaturaDe(id: 'vt-3', prefixo: 'VTR-03')];
      d.tempoReal.atual.receber(_evento('ViaturaCadastroAlterado', {'viatura_id': 'vt-3'}));
      await _esperar();
      expect(c.read(painelProvider).value!.viaturas, hasLength(3));
    });

    test('eventos de ocorrência e despacho recarregam ocorrências e ordens', () async {
      final c = await iniciar();
      d.ocorrencias.ocorrencias.remove('oc-2');
      d.despacho.ordens = [];
      d.tempoReal.atual.receber(_evento('OcorrenciaEncerrada', {'ocorrencia_id': 'oc-2'}));
      await _esperar();
      final estado = c.read(painelProvider).value!;
      expect(estado.ocorrencias.map((o) => o.id), ['oc-1']);
      expect(estado.ordensAtivas, isEmpty);
    });

    test('evento com código desconhecido é ignorado sem derrubar o painel', () async {
      final c = await iniciar();
      d.tempoReal.atual.receber(
        _evento('ViaturaSituacaoAlterada', {'viatura_id': 'vt-1', 'situacao': 'VOANDO'}),
      );
      await _esperar();
      expect(c.read(painelProvider).value!.viatura('vt-1')!.situacao, SituacaoViatura.disponivel);
    });

    test('ao reconectar recarrega tudo por REST', () async {
      final c = await iniciar([
        parametrosTempoRealProvider.overrideWithValue(
          const ParametrosTempoReal(esperasReconexao: [Duration(milliseconds: 1)]),
        ),
      ]);
      d.frota.viaturas = [viaturaDe()];
      d.tempoReal.atual.cair(1006);
      await _esperar(const Duration(milliseconds: 20));
      expect(d.tempoReal.canais, hasLength(2));
      expect(c.read(painelProvider).value!.viaturas, hasLength(1));
    });

    test('viatura sem posição nova passa a sem sinal depois de 60 s', () async {
      final c = await iniciar([
        intervaloSinalProvider.overrideWithValue(const Duration(milliseconds: 1)),
      ]);
      expect(c.read(painelProvider).value!.semSinal, isEmpty);
      d.relogio.instante = agora.add(const Duration(seconds: 55));
      await _esperar(const Duration(milliseconds: 10));
      expect(
        c.read(painelProvider).value!.semSinal.map((v) => v.id),
        unorderedEquals(['vt-1', 'vt-2']),
      );
    });

    test('despachar emite a ordem e recarrega o painel', () async {
      final c = await iniciar();
      final ordem = await c
          .read(painelProvider.notifier)
          .despachar(ocorrenciaId: 'oc-1', viaturaId: 'vt-1', observacoes: ' ');
      expect(ordem.ocorrenciaId, 'oc-1');
      expect(d.despacho.despachos, [('oc-1', 'vt-1', null)]);
      expect(c.read(painelProvider).value!.ordemDaViatura('vt-1'), isNotNull);
    });

    test('recusa do backend no despacho chega à tela como Falha', () async {
      final c = await iniciar();
      d.despacho.falhaNoDespacho = const Falha(TipoFalha.conflito, detalhe: 'Indisponível.');
      await expectLater(
        c.read(painelProvider.notifier).despachar(ocorrenciaId: 'oc-1', viaturaId: 'vt-1'),
        throwsA(isA<Falha>()),
      );
    });

    test('encerrar e alterar disponibilidade atualizam o estado', () async {
      final c = await iniciar();
      final notifier = c.read(painelProvider.notifier);
      await notifier.encerrar('oc-2', 'Suspeito conduzido.');
      expect(d.despacho.encerramentos, [('oc-2', 'Suspeito conduzido.')]);
      expect(c.read(painelProvider).value!.ordensAtivas, isEmpty);

      await notifier.alterarDisponibilidade(c.read(painelProvider).value!.viatura('vt-1')!);
      expect(c.read(painelProvider).value!.viatura('vt-1')!.situacao, SituacaoViatura.indisponivel);
    });

    test('o painel mantém a conexão ao vivo', () async {
      final c = await iniciar();
      c.listen(estadoConexaoTempoRealProvider, (_, _) {});
      await _esperar();
      expect(c.read(estadoConexaoTempoRealProvider).value, EstadoConexao.conectado);
    });
  });
}
