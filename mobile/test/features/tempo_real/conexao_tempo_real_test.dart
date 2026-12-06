import 'dart:convert';
import 'dart:io';

import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/core/config/ambiente.dart';
import 'package:sgopi_mobile/features/autenticacao/application/controlador_sessao.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/tempo_real/application/conexao_tempo_real.dart';
import 'package:sgopi_mobile/features/tempo_real/data/tempo_real_websocket.dart';
import 'package:sgopi_mobile/features/tempo_real/domain/tempo_real.dart';

import '../../fakes/container.dart';
import '../../fakes/exemplos.dart';
import '../../fakes/fakes.dart';

String _mensagem(String tipo, [Map<String, Object?> dados = const {}]) =>
    jsonEncode({'tipo': tipo, 'ocorrido_em': '2026-12-06T15:00:00+00:00', 'dados': dados});

const _segundo = Duration(seconds: 1);

void main() {
  group('ConexaoTempoReal', () {
    late PortaTempoRealFake porta;
    late List<EstadoConexao> estados;
    late List<EventoTempoReal> eventos;
    late int reconexoes;
    late int recusas;
    String? token;

    ConexaoTempoReal iniciar(FakeAsync async) {
      final conexao = ConexaoTempoReal(
        porta: porta,
        parametros: const ParametrosTempoReal(),
        token: () => token,
        aoRecusarSessao: () => recusas++,
      );
      conexao.estados.listen(estados.add);
      conexao.eventos.listen(eventos.add);
      conexao.reconexoes.listen((_) => reconexoes++);
      conexao.iniciar();
      async.flushMicrotasks();
      return conexao;
    }

    setUp(() {
      porta = PortaTempoRealFake();
      estados = [];
      eventos = [];
      reconexoes = 0;
      recusas = 0;
      token = 'jwt-1';
    });

    test('sem token não tenta conectar', () {
      fakeAsync((async) {
        token = null;
        final conexao = iniciar(async);
        expect(porta.tokens, isEmpty);
        expect(conexao.estado, EstadoConexao.desconectado);
      });
    });

    test('conecta com o token e entrega os eventos decodificados', () {
      fakeAsync((async) {
        final conexao = iniciar(async);
        expect(porta.tokens, ['jwt-1']);
        expect(conexao.estado, EstadoConexao.conectado);
        expect(estados, [
          EstadoConexao.desconectado,
          EstadoConexao.conectando,
          EstadoConexao.conectado,
        ]);

        porta.atual.receber(_mensagem('PosicaoAtualizada', {'viatura_id': 'v-1'}));
        porta.atual.receber('isto não é JSON');
        porta.atual.receber(jsonEncode({'sem': 'tipo'}));
        async.flushMicrotasks();

        expect(eventos.single.tipo, 'PosicaoAtualizada');
        expect(eventos.single.dados['viatura_id'], 'v-1');
        expect(eventos.single.ocorridoEm, DateTime.utc(2026, 12, 6, 15));
      });
    });

    test('mantém a conexão viva com ping a cada 25 s', () {
      fakeAsync((async) {
        iniciar(async);
        async.elapse(const Duration(seconds: 24));
        expect(porta.atual.enviados, isEmpty);
        async.elapse(_segundo);
        expect(porta.atual.enviados, [mensagemPing]);
        async.elapse(const Duration(seconds: 25));
        expect(porta.atual.enviados, [mensagemPing, mensagemPing]);
      });
    });

    test('queda comum reconecta com espera crescente e avisa quem assina', () {
      fakeAsync((async) {
        final conexao = iniciar(async);
        porta.falhasPendentes = 1;
        porta.atual.cair(1006);
        async.flushMicrotasks();
        expect(conexao.estado, EstadoConexao.reconectando);

        async.elapse(_segundo); // 1ª espera: 1 s, e o handshake falha
        expect(porta.tokens, hasLength(2));
        expect(reconexoes, 0);

        async.elapse(const Duration(milliseconds: 1999));
        expect(porta.tokens, hasLength(2), reason: '2ª espera é de 2 s');
        async.elapse(const Duration(milliseconds: 1));
        expect(porta.tokens, hasLength(3));
        expect(conexao.estado, EstadoConexao.conectado);
        expect(reconexoes, 1);
      });
    });

    test('1008 encerra a sessão do app e não reconecta', () {
      fakeAsync((async) {
        final conexao = iniciar(async);
        porta.atual.cair(codigoSessaoRecusada);
        async.flushMicrotasks();
        async.elapse(const Duration(minutes: 1));

        expect(recusas, 1);
        expect(porta.tokens, hasLength(1));
        expect(conexao.estado, EstadoConexao.desconectado);
      });
    });

    test('token recusado no handshake encerra a sessão sem insistir', () {
      fakeAsync((async) {
        porta.recusarToken = true;
        final conexao = iniciar(async);
        async.elapse(const Duration(minutes: 1));

        expect(recusas, 1);
        expect(porta.tokens, hasLength(1));
        expect(conexao.estado, EstadoConexao.desconectado);
      });
    });

    test('encerrar fecha o canal e para as tentativas', () {
      fakeAsync((async) {
        final conexao = iniciar(async);
        final canal = porta.atual;
        conexao.encerrar();
        async.flushMicrotasks();
        async.elapse(const Duration(minutes: 1));

        expect(canal.fechado, isTrue);
        expect(canal.enviados, isEmpty);
        expect(porta.tokens, hasLength(1));
      });
    });
  });

  group('conexaoTempoRealProvider', () {
    test('usa o token da sessão e fecha ao sair', () async {
      final d = Dubles()..armazenamento.sessao = sessaoDe(Papel.operadorCentral);
      final c = d.container();
      await c.read(controladorSessaoProvider.future);

      final assinatura = c.listen(conexaoTempoRealProvider, (_, _) {});
      await Future<void>.delayed(Duration.zero);
      expect(d.tempoReal.tokens, ['jwt-OPERADOR_CENTRAL']);
      final canal = d.tempoReal.atual;

      await c.read(controladorSessaoProvider.notifier).sair();
      c.read(conexaoTempoRealProvider);
      await Future<void>.delayed(Duration.zero);
      expect(canal.fechado, isTrue);
      expect(d.tempoReal.tokens, hasLength(1), reason: 'sem sessão não reconecta');
      assinatura.close();
    });
  });

  group('TempoRealWebSocket', () {
    test('reconhece a recusa do token pelo status do handshake', () {
      const recusa = WebSocketException(
        "Connection to 'http://localhost:8000/v1/tempo-real#' was not upgraded to websocket, "
        'HTTP status code: 403',
      );
      expect(handshakeRecusado(recusa), isTrue);
      expect(handshakeRecusado(const WebSocketException('HTTP status code: 502')), isFalse);
      expect(handshakeRecusado(const SocketException('Connection refused')), isFalse);
    });
  });

  group('urlTempoRealDe', () {
    test('troca o esquema e acrescenta o caminho do WebSocket', () {
      expect(
        urlTempoRealDe('http://localhost:8000').toString(),
        'ws://localhost:8000/v1/tempo-real',
      );
      expect(
        urlTempoRealDe('https://sgopi.exemplo.br/api/').toString(),
        'wss://sgopi.exemplo.br/api/v1/tempo-real',
      );
    });
  });
}
