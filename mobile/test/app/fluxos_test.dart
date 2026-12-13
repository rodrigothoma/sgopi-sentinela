import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sgopi_mobile/app/app.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/ocorrencias/data/ocorrencia_mapper.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/arquivo_evidencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/despacho.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/preferencias/domain/preferencias.dart';
import 'package:sgopi_mobile/features/revisao/domain/decisao_revisao.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import '../fakes/container.dart';
import '../fakes/exemplos.dart';

Future<void> _abrirApp(WidgetTester tester, Dubles d) async {
  tester.platformDispatcher
    ..localesTestValue = const [Locale('pt', 'BR')]
    // Texto ampliado (acessibilidade): estouros de layout falham o teste.
    ..textScaleFactorTestValue = 1.3;
  // Tela de celular comum (360×780 dp), em vez dos 800×600 padrão do teste.
  tester.view
    ..physicalSize = const Size(1080, 2340)
    ..devicePixelRatio = 3;
  addTearDown(tester.platformDispatcher.clearAllTestValues);
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(overrides: d.substituicoes, retry: (_, _) => null, child: const AppSgopi()),
  );
  await tester.pumpAndSettle();
}

/// Central com uma ocorrência a despachar (oc-1), uma em atendimento pela VTR-02 (oc-2)
/// e a VTR-01 parada com sinal.
Dubles _central() {
  final d = Dubles()..autenticacao.usuarios['operador'] = sessaoDe(Papel.operadorCentral);
  for (final (id, status, protocolo) in [
    ('oc-1', 'VALIDADA', 'BO-2026-000201'),
    ('oc-2', 'EM_ATENDIMENTO', 'BO-2026-000202'),
  ]) {
    d.ocorrencias.ocorrencias[id] = OcorrenciaMapper.detalheDeJson(
      detalheJson(id: id, status: status, protocolo: protocolo),
    );
  }
  d.frota.viaturas = [
    viaturaDe(),
    viaturaDe(id: 'vt-2', prefixo: 'VTR-02', situacao: SituacaoViatura.emDeslocamento),
  ];
  d.despacho.ordens = [ordemDe(ocorrenciaId: 'oc-2', viaturaId: 'vt-2')];
  d.despacho.sugestoesDaOcorrencia = SugestoesDespacho(
    sugestoes: [SugestaoViatura(viatura: viaturaDe(), distanciaKm: 1.234)],
    semElegiveis: false,
    disponiveisSemPosicao: const [],
  );
  return d;
}

String _evento(String tipo, Map<String, Object?> dados) =>
    jsonEncode({'tipo': tipo, 'ocorrido_em': '2026-11-22T15:00:00+00:00', 'dados': dados});

/// Delegado com duas ocorrências validadas; a oc-1 tem vítima (e-1) e suspeito (e-2).
Dubles _cartorio() {
  final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
  for (final (id, protocolo) in [('oc-1', 'BO-2026-000301'), ('oc-2', 'BO-2026-000302')]) {
    d.ocorrencias.ocorrencias[id] = OcorrenciaMapper.detalheDeJson(
      detalheJson(
        id: id,
        status: 'VALIDADA',
        protocolo: protocolo,
        envolvidos: [
          envolvidoJson(id: 'e-1', nome: 'Maria Silva', tipo: 'VITIMA'),
          envolvidoJson(id: 'e-2', nome: 'João Souza', tipo: 'SUSPEITO'),
        ],
      ),
    );
  }
  return d;
}

Future<void> _entrar(WidgetTester tester, String login, {String senha = 'Senha@123'}) async {
  await tester.enterText(find.byKey(const Key('login.usuario')), login);
  await tester.enterText(find.byKey(const Key('login.senha')), senha);
  await _tocar(tester, find.byKey(const Key('login.entrar')));
}

/// Rola a lista vertical até o alvo (o ListView só constrói o que está na tela) e toca.
Future<void> _tocar(WidgetTester tester, Finder alvo) async {
  if (alvo.evaluate().isEmpty) {
    // A maior lista vertical da tela (campos de texto também têm Scrollable interno).
    final listas =
        find
            .byWidgetPredicate((w) => w is Scrollable && w.axisDirection == AxisDirection.down)
            .evaluate()
            .toList()
          ..sort((a, b) => b.size!.height.compareTo(a.size!.height));
    await tester.scrollUntilVisible(
      alvo,
      200,
      scrollable: find.byElementPredicate((e) => e == listas.first),
    );
  }
  await tester.ensureVisible(alvo);
  await tester.pumpAndSettle();
  await tester.tap(alvo);
  await tester.pumpAndSettle();
}

void main() {
  setUpAll(initializeDateFormatting);

  testWidgets('login recusado mostra a mensagem do backend com a referência', (tester) async {
    await _abrirApp(tester, Dubles());
    await _entrar(tester, 'agente', senha: 'errada');
    expect(find.text('Credenciais inválidas. (ref. abcdef12)'), findsOneWidget);
  });

  testWidgets('papel sem fluxo no app vê o aviso para usar o sistema web', (tester) async {
    final d = Dubles()..autenticacao.usuarios['perito'] = sessaoDe(Papel.perito);
    await _abrirApp(tester, d);
    await _entrar(tester, 'perito');
    expect(find.text('Perfil sem acesso no app'), findsOneWidget);
  });

  testWidgets('Agente registra ocorrência com GPS e envolvido e recebe o protocolo', (
    tester,
  ) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    expect(find.text('Minhas ocorrências'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('minhas.registrar')));
    await tester.enterText(find.byKey(const Key('ocorrencia.natureza')), 'Furto');
    await tester.enterText(
      find.byKey(const Key('ocorrencia.descricao')),
      'Subtração de celular na saída do mercado.',
    );
    await tester.enterText(find.byKey(const Key('ocorrencia.localizacao')), 'Rua Andradas, 100');

    await _tocar(tester, find.byKey(const Key('ocorrencia.enviar')));
    expect(find.textContaining('Adicione ao menos um envolvido.'), findsWidgets);
    expect(d.ocorrencias.registradas, isEmpty);

    await _tocar(tester, find.byKey(const Key('ocorrencia.adicionarEnvolvido')));
    await tester.enterText(find.byKey(const Key('envolvido.nome')), 'Maria Silva');
    await _tocar(tester, find.byKey(const Key('envolvido.confirmar')));
    await _tocar(tester, find.byKey(const Key('ocorrencia.enviar')));

    expect(find.textContaining('Protocolo BO-2026-000999'), findsOneWidget);
    final registrada = d.ocorrencias.registradas.single;
    expect(registrada.coordenada?.latitude, -29.78);
    expect(registrada.envolvidos.single.nome, 'Maria Silva');

    await _tocar(tester, find.text('OK'));
    expect(find.text('Ocorrência'), findsOneWidget);
  });

  testWidgets('Delegado devolve da fila exigindo justificativa', (tester) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final pendente = OcorrenciaMapper.detalheDeJson(detalheJson());
    d.ocorrencias.ocorrencias[pendente.id] = pendente;
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');

    expect(find.text('Fila de revisão'), findsOneWidget);
    await _tocar(tester, find.text('BO-2026-000123'));
    await _tocar(tester, find.byKey(const Key('revisao.devolver')));

    await tester.enterText(find.byKey(const Key('decisao.texto')), 'curta');
    await _tocar(tester, find.byKey(const Key('decisao.confirmar')));
    expect(find.textContaining('ao menos 10 caracteres'), findsOneWidget);
    expect(d.revisao.decisoes, isEmpty);

    await tester.enterText(
      find.byKey(const Key('decisao.texto')),
      'Falta qualificar a testemunha.',
    );
    await _tocar(tester, find.byKey(const Key('decisao.confirmar')));
    expect(d.revisao.decisoes.single.$2, isA<Devolver>());
    expect(find.text('Ocorrência devolvida ao Agente.'), findsOneWidget);
    expect(find.text('Fila de revisão'), findsOneWidget);
  });

  testWidgets('Delegado não vê botão Devolver em comunicação pública', (tester) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final publica = OcorrenciaMapper.detalheDeJson(detalheJson(origem: 'PUBLICA'));
    d.ocorrencias.ocorrencias[publica.id] = publica;
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');

    await _tocar(tester, find.text('BO-2026-000123'));
    expect(find.byKey(const Key('revisao.devolver')), findsNothing);
    expect(find.byKey(const Key('revisao.avisoPublicaNaoDevolvivel')), findsOneWidget);
    expect(find.byKey(const Key('revisao.validar')), findsOneWidget);
    expect(find.byKey(const Key('revisao.rejeitar')), findsOneWidget);
  });

  testWidgets('Delegado abre a foto da evidência durante a revisão', (tester) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final pendente = OcorrenciaMapper.detalheDeJson(detalheJson(evidencias: 1));
    d.ocorrencias.ocorrencias[pendente.id] = pendente;
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    await _tocar(tester, find.text('BO-2026-000123'));

    await _tocar(tester, find.byKey(const Key('evidencia.ev-0')));
    expect(d.ocorrencias.downloads.single, (pendente.id, 'ev-0'));
    expect(find.byKey(const Key('evidencia.imagem')), findsOneWidget);

    await _tocar(tester, find.byType(CloseButton));
    expect(find.byKey(const Key('revisao.validar')), findsOneWidget);
  });

  testWidgets('evidência adulterada mostra o erro do backend e permite tentar de novo', (
    tester,
  ) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final pendente = OcorrenciaMapper.detalheDeJson(detalheJson(evidencias: 1));
    d.ocorrencias
      ..ocorrencias[pendente.id] = pendente
      ..conteudoEvidencia = const Falha(
        TipoFalha.conflito,
        detalhe: 'Integridade da evidência comprometida',
        requestId: 'abcdef1234567890',
      );
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    await _tocar(tester, find.text('BO-2026-000123'));
    await _tocar(tester, find.byKey(const Key('evidencia.ev-0')));

    expect(find.textContaining('Integridade da evidência comprometida'), findsOneWidget);
    d.ocorrencias.conteudoEvidencia = pngMinimo;
    await _tocar(tester, find.text('Tentar novamente'));
    expect(find.byKey(const Key('evidencia.imagem')), findsOneWidget);
    expect(d.ocorrencias.downloads, hasLength(2));
  });

  testWidgets('barra inferior mostra as abas do papel e o selo de não lidas', (tester) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    d.notificacoes.itens.addAll([notificacaoDe(id: 'a'), notificacaoDe(id: 'b')]);
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');

    expect(find.byKey(const Key('aba.ocorrencias')), findsOneWidget);
    expect(find.byKey(const Key('aba.notificacoes')), findsOneWidget);
    expect(find.byKey(const Key('aba.ajustes')), findsOneWidget);
    expect(find.byKey(const Key('aba.cartorio')), findsOneWidget);
    expect(find.byKey(const Key('aba.revisao')), findsNothing);
    expect(
      find.descendant(of: find.byKey(const Key('aba.notificacoes')), matching: find.text('2')),
      findsOneWidget,
    );
  });

  testWidgets('tocar na notificação marca como lida e abre a revisão da ocorrência', (
    tester,
  ) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final pendente = OcorrenciaMapper.detalheDeJson(detalheJson());
    d.ocorrencias.ocorrencias[pendente.id] = pendente;
    d.notificacoes.itens.add(notificacaoDe(ocorrenciaId: pendente.id, tipo: 'NOVA_OCORRENCIA'));
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');

    await _tocar(tester, find.byKey(const Key('aba.notificacoes')));
    expect(find.text('há 5 min', findRichText: true), findsNothing);
    expect(find.textContaining('há 5 min'), findsOneWidget);
    await _tocar(tester, find.byKey(const Key('notificacao.n-1')));

    expect(d.notificacoes.marcadas, ['n-1']);
    expect(find.byKey(const Key('revisao.validar')), findsOneWidget);
    expect(find.byKey(const Key('aba.notificacoes')), findsNothing, reason: 'fluxo sem a barra');

    // `pageBack` do flutter_test não conhece o BackButton do pacote material_ui.
    await _tocar(tester, find.byType(BackButton));
    expect(find.byKey(const Key('notificacao.naoLida')), findsNothing);
    expect(find.byKey(const Key('aba.notificacoes')), findsOneWidget);
  });

  testWidgets('ajustes trocam tema e idioma na hora e guardam a escolha', (tester) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    await _tocar(tester, find.byKey(const Key('aba.ajustes')));
    expect(find.text('Agente · AGENTE'), findsOneWidget);

    await _tocar(tester, find.text('Escuro'));
    expect(tester.widget<MaterialApp>(find.byType(MaterialApp)).themeMode, ThemeMode.dark);

    await _tocar(tester, find.byKey(const Key('ajustes.idioma.en')));
    expect(find.text('Language'), findsOneWidget);
    expect(find.text('Settings'), findsWidgets);
    expect(find.text('Notifications'), findsOneWidget);
    expect(
      d.preferencias.preferencias,
      const Preferencias(tema: ModoTema.escuro, idioma: IdiomaApp.en),
    );
  });

  testWidgets('sair pelos ajustes pede confirmação e volta ao login', (tester) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    await _tocar(tester, find.byKey(const Key('aba.ajustes')));

    await _tocar(tester, find.byKey(const Key('ajustes.sair')));
    await _tocar(tester, find.byKey(const Key('ajustes.confirmarSair')));
    expect(find.byKey(const Key('login.entrar')), findsOneWidget);
    expect(d.armazenamento.sessao, isNull);
  });

  testWidgets('o login já permite escolher o idioma', (tester) async {
    await _abrirApp(tester, Dubles());
    await _tocar(tester, find.byKey(const Key('preferencias.idioma')));
    await _tocar(tester, find.text('English').last);
    expect(find.text('Sign in'), findsWidgets);
  });

  testWidgets('Operador vê o painel ao vivo e a posição nova devolve o sinal da viatura', (
    tester,
  ) async {
    final d = _central();
    d.frota.viaturas = [
      d.frota.viaturas.first,
      viaturaDe(
        id: 'vt-2',
        prefixo: 'VTR-02',
        situacao: SituacaoViatura.emDeslocamento,
        idadePosicao: const Duration(minutes: 5),
      ),
    ];
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    expect(find.text('Painel tático'), findsOneWidget);
    expect(find.byKey(const Key('painel.mapa')), findsOneWidget);
    expect(find.byKey(const Key('painel.conexao.conectado')), findsOneWidget);
    expect(find.byKey(const Key('aba.painel')), findsOneWidget);
    Text kpi(String chave) => tester.widget<Text>(find.byKey(Key('painel.kpi.$chave')));
    expect(kpi('ativas').data, '2');
    expect(kpi('emAtendimento').data, '1');
    expect(kpi('semSinal').data, '1');

    d.tempoReal.atual.receber(
      _evento('PosicaoAtualizada', {
        'viatura_id': 'vt-2',
        'prefixo': 'VTR-02',
        'situacao': 'EM_DESLOCAMENTO',
        'latitude': -29.785,
        'longitude': -55.795,
        'registrada_em': '2026-11-22T15:00:00+00:00',
      }),
    );
    await tester.pumpAndSettle();
    expect(kpi('semSinal').data, '0');
  });

  testWidgets('Operador despacha a viatura sugerida com observações', (tester) async {
    final d = _central();
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    await _tocar(tester, find.byKey(const Key('painel.ocorrencia.oc-1')));
    expect(find.text('Despacho'), findsOneWidget);
    expect(find.text('#1 VTR-01'), findsOneWidget);
    expect(find.text('1,23 km'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('despacho.observacoes')), 'Entrar pela rua B');
    await _tocar(tester, find.byKey(const Key('despacho.despachar.vt-1')));
    expect(find.text('Despachar VTR-01 para BO-2026-000201?'), findsOneWidget);
    await _tocar(tester, find.byKey(const Key('despacho.confirmar')));
    expect(find.text('Ordem OD-2026-000101 emitida para VTR-01'), findsOneWidget);
    expect(d.despacho.despachos, [('oc-1', 'vt-1', 'Entrar pela rua B')]);
  });

  testWidgets('encerrar o atendimento exige o desfecho e volta ao painel', (tester) async {
    final d = _central();
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    await _tocar(tester, find.byKey(const Key('painel.ocorrencia.oc-2')));
    expect(find.text('OD-2026-000001 · VTR-02'), findsOneWidget);
    expect(find.text('Viatura de apoio'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('despacho.encerrar')));
    expect(find.text('Descreva o desfecho do atendimento.'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('despacho.desfecho')), 'Suspeito conduzido.');
    await _tocar(tester, find.byKey(const Key('despacho.encerrar')));
    await _tocar(tester, find.byKey(const Key('despacho.confirmar')));
    expect(d.despacho.encerramentos, [('oc-2', 'Suspeito conduzido.')]);
    expect(find.text('Atendimento encerrado'), findsOneWidget);
    expect(find.text('Painel tático'), findsOneWidget);
  });

  testWidgets('no modo lista o Operador tira a viatura de serviço pela folha', (tester) async {
    final d = _central();
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    await _tocar(tester, find.byKey(const Key('painel.alternarModo')));
    expect(find.byKey(const Key('painel.mapa')), findsNothing);
    await _tocar(tester, find.text('Viaturas (2)'));
    await _tocar(tester, find.byKey(const Key('painel.viatura.vt-1')));
    expect(find.byKey(const Key('painel.folhaViatura')), findsOneWidget);
    expect(find.byKey(const Key('painel.centralizar')), findsNothing);

    await _tocar(tester, find.byKey(const Key('painel.disponibilidade')));
    expect(d.frota.alteracoes, [('vt-1', SituacaoViatura.indisponivel)]);
    expect(find.text('VTR-01: Indisponível'), findsOneWidget);
  });

  testWidgets('chegada da viatura ao local aparece como aviso', (tester) async {
    final d = _central();
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    d.tempoReal.atual.receber(
      _evento('ViaturaChegouAoLocal', {
        'viatura_id': 'vt-2',
        'prefixo': 'VTR-02',
        'situacao': 'OPERANDO',
        'numero_protocolo': 'BO-2026-000202',
        'numero_ordem': 'OD-2026-000001',
      }),
    );
    await tester.pumpAndSettle();
    expect(find.text('VTR-02 chegou ao local (BO-2026-000202, OD-2026-000001)'), findsOneWidget);
  });

  testWidgets('Delegado acompanha pelo painel sem despachar e encerra o atendimento', (
    tester,
  ) async {
    final d = _central()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    expect(find.text('Fila de revisão'), findsOneWidget);
    await _tocar(tester, find.byKey(const Key('aba.painel')));
    expect(find.text('Painel tático'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('painel.ocorrencia.oc-1')));
    expect(find.text('Atendimento'), findsOneWidget);
    expect(find.byKey(const Key('despacho.aguardandoCentral')), findsOneWidget);
    expect(find.byKey(const Key('despacho.observacoes')), findsNothing);
    await _tocar(tester, find.byType(BackButton));

    await _tocar(tester, find.byKey(const Key('painel.ocorrencia.oc-2')));
    expect(find.text('OD-2026-000001 · VTR-02'), findsOneWidget);
    expect(find.text('Viatura de apoio'), findsNothing);
    await tester.enterText(find.byKey(const Key('despacho.desfecho')), 'Suspeito conduzido.');
    await _tocar(tester, find.byKey(const Key('despacho.encerrar')));
    await _tocar(tester, find.byKey(const Key('despacho.confirmar')));
    expect(d.despacho.encerramentos, [('oc-2', 'Suspeito conduzido.')]);
    expect(d.despacho.consultasSugestoes, isEmpty, reason: 'o Delegado não pede sugestões (403)');
  });

  testWidgets('Agente busca e filtra as próprias ocorrências', (tester) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    for (final (id, protocolo, natureza) in [
      ('oc-1', 'BO-2026-000301', 'Furto'),
      ('oc-2', 'BO-2026-000302', 'Roubo'),
    ]) {
      d.ocorrencias.ocorrencias[id] = OcorrenciaMapper.detalheDeJson(
        detalheJson(id: id, protocolo: protocolo, natureza: natureza),
      );
    }
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    expect(find.text('BO-2026-000301'), findsOneWidget);
    expect(find.text('BO-2026-000302'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('busca.filtros')));
    await tester.enterText(find.byKey(const Key('busca.natureza')), 'roubo');
    await _tocar(tester, find.byKey(const Key('busca.aplicar')));
    expect(find.text('BO-2026-000301'), findsNothing);
    expect(find.text('BO-2026-000302'), findsOneWidget);
    expect(d.ocorrencias.consultas.last.$1.busca.natureza, 'roubo');

    await tester.enterText(find.byKey(const Key('busca.texto')), 'praça');
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pumpAndSettle();
    expect(find.text('Nenhuma ocorrência para esta busca'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('busca.limparVazia')));
    expect(find.text('BO-2026-000301'), findsOneWidget);
    expect(find.text('BO-2026-000302'), findsOneWidget);
  });

  testWidgets('Agente marca no mapa o local do fato em vez do GPS', (tester) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    await _tocar(tester, find.byKey(const Key('minhas.registrar')));
    await tester.enterText(find.byKey(const Key('ocorrencia.natureza')), 'Furto');
    await tester.enterText(
      find.byKey(const Key('ocorrencia.descricao')),
      'Subtração de celular na saída do mercado.',
    );
    await tester.enterText(find.byKey(const Key('ocorrencia.localizacao')), 'Praça Getúlio Vargas');
    expect(find.text('Coordenada: -29.780000, -55.790000'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('formulario.marcarNoMapa')));
    final mapa = find.byKey(const Key('seletorLocal.mapa'));
    await tester.tapAt(tester.getCenter(mapa) + const Offset(60, 0));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pumpAndSettle();
    await _tocar(tester, find.byKey(const Key('seletorLocal.usar')));
    expect(find.text('Coordenada: -29.780000, -55.790000'), findsNothing);

    await _tocar(tester, find.byKey(const Key('ocorrencia.adicionarEnvolvido')));
    await tester.enterText(find.byKey(const Key('envolvido.nome')), 'Maria Silva');
    await _tocar(tester, find.byKey(const Key('envolvido.confirmar')));
    await _tocar(tester, find.byKey(const Key('ocorrencia.enviar')));
    final coordenada = d.ocorrencias.registradas.single.coordenada!;
    expect(coordenada.longitude, greaterThan(-55.79), reason: 'tocou à direita do centro');
    expect(coordenada.latitude, closeTo(-29.78, 0.0005));
  });

  testWidgets('Delegado instaura inquérito, vincula outra ocorrência e conclui', (tester) async {
    final d = _cartorio();
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    await _tocar(tester, find.byKey(const Key('aba.cartorio')));
    expect(find.text('Nenhum inquérito neste filtro.'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('inqueritos.instaurar')));
    await tester.enterText(find.byKey(const Key('instaurar.ementa')), 'Curta');
    await _tocar(tester, find.byKey(const Key('instaurar.enviar')));
    expect(find.text('A ementa precisa de pelo menos 10 caracteres.'), findsOneWidget);
    expect(d.inqueritos.instaurados, isEmpty);

    await tester.enterText(
      find.byKey(const Key('instaurar.ementa')),
      'Furtos em série no centro de Alegrete',
    );
    await _tocar(tester, find.byKey(const Key('instaurar.adicionar')));
    await _tocar(tester, find.byKey(const Key('seletorOcorrencias.oc-1')));
    await _tocar(tester, find.byKey(const Key('seletorOcorrencias.confirmar')));
    expect(find.byKey(const Key('instaurar.ocorrencia.oc-1')), findsOneWidget);
    await _tocar(tester, find.byKey(const Key('instaurar.enviar')));

    final (ementa, iniciais) = d.inqueritos.instaurados.single;
    expect(ementa, 'Furtos em série no centro de Alegrete');
    expect(iniciais, ['oc-1']);
    expect(find.text('IP-2026-000101'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('inquerito.vincular')));
    expect(find.byKey(const Key('seletorOcorrencias.oc-1')), findsNothing);
    await _tocar(tester, find.byKey(const Key('seletorOcorrencias.oc-2')));
    await _tocar(tester, find.byKey(const Key('seletorOcorrencias.confirmar')));
    final (_, vinculadas) = d.inqueritos.vinculos.single;
    expect(vinculadas, ['oc-2']);
    expect(find.text('1 ocorrência vinculada'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('inquerito.concluir')));
    await tester.enterText(find.byKey(const Key('dialogo.texto')), 'Autoria identificada.');
    await _tocar(tester, find.byKey(const Key('dialogo.confirmar')));
    expect(d.inqueritos.conclusoes.single, ('iq-n1', 'Autoria identificada.'));
    expect(find.text('Inquérito concluído'), findsOneWidget);
    expect(find.byKey(const Key('inquerito.concluir')), findsNothing);
  });

  testWidgets('Delegado concede medida escolhendo vítima e agressor, renova e revoga', (
    tester,
  ) async {
    final d = _cartorio();
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');
    await _tocar(tester, find.byKey(const Key('aba.cartorio')));
    await _tocar(tester, find.byKey(const Key('cartorio.medidas')));
    await _tocar(tester, find.byKey(const Key('medidas.conceder')));

    await _tocar(tester, find.byKey(const Key('conceder.ocorrencia')));
    await _tocar(tester, find.byKey(const Key('seletorOcorrencias.oc-1')));
    await _tocar(tester, find.byKey(const Key('conceder.vitima.e-1')));
    await _tocar(tester, find.byKey(const Key('conceder.agressor.e-1')));
    await _tocar(tester, find.byKey(const Key('conceder.tipo.proibicaoDeContato')));
    await _tocar(tester, find.byKey(const Key('conceder.enviar')));
    expect(find.text('A vítima e o agressor precisam ser pessoas diferentes.'), findsOneWidget);
    expect(d.medidas.concessoes, isEmpty);

    await _tocar(tester, find.byKey(const Key('conceder.agressor.e-2')));
    await _tocar(tester, find.byKey(const Key('conceder.enviar')));
    final dados = d.medidas.concessoes.single;
    expect((dados.ocorrenciaId, dados.vitimaId, dados.agressorId), ('oc-1', 'e-1', 'e-2'));
    expect(dados.prazoDias, 90);
    expect(find.text('MPU-2026-000101'), findsOneWidget);
    expect(find.text('Maria Silva'), findsOneWidget);
    expect(find.text('João Souza'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('medida.renovar')));
    await tester.enterText(
      find.byKey(const Key('renovar.justificativa')),
      'Agressor voltou a rondar a casa.',
    );
    await _tocar(tester, find.byKey(const Key('renovar.confirmar')));
    expect(d.medidas.renovacoes.single, ('mp-n1', 90, 'Agressor voltou a rondar a casa.'));

    await _tocar(tester, find.byKey(const Key('medida.revogar')));
    await tester.enterText(find.byKey(const Key('dialogo.texto')), 'Decisão judicial.');
    await _tocar(tester, find.byKey(const Key('dialogo.confirmar')));
    expect(d.medidas.revogacoes.single, ('mp-n1', 'Decisão judicial.'));
    expect(find.byKey(const Key('medida.renovar')), findsNothing);
  });

  testWidgets('Agente vê só as medidas protetivas, sem ações', (tester) async {
    final d = Dubles()..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente);
    d.ocorrencias.ocorrencias['oc-1'] = OcorrenciaMapper.detalheDeJson(
      detalheJson(
        envolvidos: [
          envolvidoJson(id: 'e-1', nome: 'Maria Silva', tipo: 'VITIMA'),
          envolvidoJson(id: 'e-2', nome: 'João Souza', tipo: 'SUSPEITO'),
        ],
      ),
    );
    d.medidas
      ..guardar(medidaJson(diasRestantes: 2))
      ..guardar(medidaJson(id: 'mp-2', numero: 'MPU-2026-000002', ocorrenciaId: 'oc-9'));
    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    await _tocar(tester, find.byKey(const Key('aba.cartorio')));

    expect(find.text('Medidas protetivas'), findsOneWidget);
    expect(find.byKey(const Key('cartorio.inqueritos')), findsNothing);
    expect(find.byKey(const Key('medidas.conceder')), findsNothing);
    expect(find.textContaining('faltam 2 dias'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('medidas.item.mp-1')));
    expect(find.text('Maria Silva'), findsOneWidget);
    expect(find.byKey(const Key('medida.renovar')), findsNothing);
    await _tocar(tester, find.byType(BackButton));

    // Ocorrência que o Agente não pode abrir: a medida aparece, sem os nomes.
    await _tocar(tester, find.byKey(const Key('medidas.item.mp-2')));
    expect(find.text('MPU-2026-000002'), findsOneWidget);
    expect(find.text('—'), findsNWidgets(2));
  });

  testWidgets('Operador consulta inquéritos e medidas sem criar', (tester) async {
    final d = _central()..inqueritos.guardar(inqueritoJson());
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');
    await _tocar(tester, find.byKey(const Key('aba.cartorio')));

    expect(find.byKey(const Key('inqueritos.item.iq-1')), findsOneWidget);
    expect(find.byKey(const Key('inqueritos.instaurar')), findsNothing);
    await _tocar(tester, find.byKey(const Key('inqueritos.item.iq-1')));
    expect(find.byKey(const Key('inquerito.vincular')), findsNothing);
    await _tocar(tester, find.byType(BackButton));

    await _tocar(tester, find.byKey(const Key('cartorio.medidas')));
    expect(find.text('Nenhuma medida neste filtro.'), findsOneWidget);
    expect(find.byKey(const Key('medidas.conceder')), findsNothing);
  });

  testWidgets('Operador configura aparelho como terminal, recebe despacho e desvincula', (
    tester,
  ) async {
    final d = Dubles()
      ..autenticacao.usuarios['operador'] = sessaoDe(Papel.operadorCentral)
      ..frota.viaturas = [viaturaDe()]
      ..terminal.situacaoAtual = SituacaoViatura.emDeslocamento
      ..terminal.ordemAtiva = OrdemAtivaTerminal(
        ordemId: 'od-1',
        numeroOrdem: 'OD-2026-000001',
        ocorrenciaId: 'oc-1',
        numeroProtocolo: 'BO-2026-000123',
        natureza: 'Roubo',
        localizacao: 'Av. Brasil, 500',
        coordenada: const Coordenada(latitude: -29.7833, longitude: -55.7919),
        prioridade: PrioridadeOcorrencia.alta,
        apoio: false,
        criadaEm: agora,
      );
    await _abrirApp(tester, d);
    await _entrar(tester, 'operador');

    await _tocar(tester, find.byKey(const Key('painel.alternarModo')));
    await _tocar(tester, find.text('Viaturas (1)'));
    await _tocar(tester, find.byKey(const Key('painel.viatura.vt-1')));
    await _tocar(tester, find.byKey(const Key('painel.usarComoTerminal')));
    await _tocar(tester, find.byKey(const Key('painel.confirmarTerminal')));

    expect(find.byKey(const Key('terminal.prefixo')), findsOneWidget);
    expect(find.text('VTR-01'), findsOneWidget);

    await _tocar(tester, find.byKey(const Key('terminal.iniciar')));
    d.rastreamentoGps.emitir(const Coordenada(latitude: -29.7800, longitude: -55.7900));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('terminal.destino')), findsOneWidget);
    expect(find.textContaining('BO-2026-000123'), findsOneWidget);
    expect(d.alertaTerminal.alertas, 1);

    await _tocar(tester, find.byKey(const Key('terminal.desvincular')));
    await _tocar(tester, find.byKey(const Key('terminal.confirmarDesvincular')));
    expect(find.byKey(const Key('login.entrar')), findsOneWidget);
  });

  testWidgets('Fila do Delegado tem 5 abas e recebe OcorrenciaCriada e notificações ao vivo', (
    tester,
  ) async {
    final d = Dubles()..autenticacao.usuarios['delegado'] = sessaoDe(Papel.delegado);
    final validada = OcorrenciaMapper.detalheDeJson(
      detalheJson(id: 'oc-val', protocolo: 'BO-2026-000500', status: 'VALIDADA'),
    );
    d.ocorrencias.ocorrencias[validada.id] = validada;
    await _abrirApp(tester, d);
    await _entrar(tester, 'delegado');

    expect(find.byKey(const Key('fila.aba.aguardando')), findsOneWidget);
    expect(find.byKey(const Key('fila.aba.emCorrecao')), findsOneWidget);
    expect(find.byKey(const Key('fila.aba.validadas')), findsOneWidget);

    d.tempoReal.atual.receber(
      jsonEncode({
        'tipo': 'OcorrenciaCriada',
        'ocorrido_em': '2026-11-22T15:02:00+00:00',
        'dados': {
          'ocorrencia_id': 'oc-nova',
          'numero_protocolo': 'BO-2026-000888',
          'natureza': 'Roubo',
          'localizacao': 'Av. Central, 42',
          'latitude': -29.78,
          'longitude': -55.79,
          'prioridade': 'URGENTE',
          'origem': 'POLICIAL',
          'criada_em': '2026-11-22T15:02:00+00:00',
        },
      }),
    );
    d.tempoReal.atual.receber(
      jsonEncode({
        'tipo': 'NOTIFICACAO_EMITIDA',
        'ocorrido_em': '2026-11-22T15:02:00+00:00',
        'dados': {
          'id': 'n-ao-vivo',
          'titulo': 'Nova ocorrência',
          'mensagem': 'BO-2026-000888 aguardando revisão.',
          'tipo': 'NOVA_OCORRENCIA',
          'prioridade': 'ALTA',
          'criada_em': '2026-11-22T15:02:00+00:00',
        },
      }),
    );
    await tester.pumpAndSettle();

    expect(find.text('BO-2026-000888'), findsOneWidget);
    expect(
      find.descendant(of: find.byKey(const Key('aba.notificacoes')), matching: find.text('1')),
      findsOneWidget,
    );

    await _tocar(tester, find.byKey(const Key('fila.aba.validadas')));
    expect(find.text('BO-2026-000500'), findsOneWidget);
  });

  testWidgets('Detalhe exibe integridade da narrativa, apreensões e abre/anexa PDF', (
    tester,
  ) async {
    final d = Dubles()
      ..autenticacao.usuarios['agente'] = sessaoDe(Papel.agente)
      ..seletorDocumento.proximo = const ArquivoEvidencia(
        caminho: '/tmp/boletim.pdf',
        nome: 'boletim.pdf',
        tamanhoBytes: 4096,
      );
    final json = detalheJson(
      hashNarrativa: 'f' * 64,
      narrativaIntegra: false,
      itensApreendidos: [
        {
          'id': 'ap-1',
          'tipo': 'OBJETO',
          'descricao': 'Celular apreendido',
          'quantidade': 1,
          'unidade': 'UNIDADE',
          'estado_conservacao': 'BOM',
          'numero_lacre': 'LAC-777',
          'numero_serie': null,
          'marca': null,
          'calibre': null,
          'localizacao_deposito': 'Depósito A',
          'localizacao_atual': 'Depósito A',
          'registrado_em': '2026-11-22T14:40:00+00:00',
          'registrado_por_id': 'u-AGENTE',
          'movimentacoes': <Object>[],
        },
      ],
    );
    (json['evidencias'] as List).add({
      'id': 'ev-pdf',
      'nome_original': 'laudo.pdf',
      'formato': 'pdf',
      'tamanho': 2048,
      'hash_sha256': 'b' * 64,
      'enviada_em': '2026-11-22T14:35:00+00:00',
    });
    final ocorrencia = OcorrenciaMapper.detalheDeJson(json);
    d.ocorrencias.ocorrencias[ocorrencia.id] = ocorrencia;

    await _abrirApp(tester, d);
    await _entrar(tester, 'agente');
    await _tocar(tester, find.text('BO-2026-000123'));

    // Anexa novo PDF pelo detalhe
    await _tocar(tester, find.byKey(const Key('detalhe.anexarPdf')));
    expect(d.ocorrencias.anexos.single.$2.nome, 'boletim.pdf');

    final rolavel = find.byType(Scrollable).last;

    // Abre PDF existente no leitor do sistema
    await tester.scrollUntilVisible(
      find.byKey(const Key('evidencia.ev-pdf')),
      200,
      scrollable: rolavel,
    );
    await _tocar(tester, find.byKey(const Key('evidencia.ev-pdf')));
    expect(d.abridorArquivo.abertos.single.$1, 'laudo.pdf');
    expect(d.abridorArquivo.abertos.single.$2, 'application/pdf');

    // Confere apreensões (somente leitura) e integridade adulterada
    await tester.scrollUntilVisible(
      find.byKey(const Key('detalhe.apreensoes')),
      200,
      scrollable: rolavel,
    );
    expect(find.textContaining('LAC-777'), findsOneWidget);
    expect(find.text('Celular apreendido'), findsOneWidget);

    await tester.scrollUntilVisible(
      find.byKey(const Key('detalhe.narrativaAdulterada')),
      200,
      scrollable: rolavel,
    );
    expect(find.text('Narrativa adulterada'), findsOneWidget);
  });
}
