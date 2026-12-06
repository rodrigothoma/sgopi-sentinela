import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../domain/tempo_real.dart';

final portaTempoRealProvider = Provider<PortaTempoReal>(
  (ref) => throw PortaNaoConfigurada('PortaTempoReal'),
);

final parametrosTempoRealProvider = Provider<ParametrosTempoReal>(
  (ref) => const ParametrosTempoReal(),
);

/// Conexão única, compartilhada por todas as telas que a usam. Abre quando a primeira
/// tela a observa, fecha quando a última sai e é refeita quando a sessão muda.
///
/// Para receber eventos: `ref.watch(conexaoTempoRealProvider).eventos.listen(...)`,
/// cancelando a assinatura no `ref.onDispose`.
final conexaoTempoRealProvider = Provider.autoDispose<ConexaoTempoReal>((ref) {
  ref.watch(sessaoAtualProvider.select((sessao) => sessao?.token));
  final sessao = ref.read(controladorSessaoProvider.notifier);
  final conexao = ConexaoTempoReal(
    porta: ref.watch(portaTempoRealProvider),
    parametros: ref.watch(parametrosTempoRealProvider),
    token: sessao.tokenVigente,
    aoRecusarSessao: sessao.expirar,
  )..iniciar();
  ref.onDispose(conexao.encerrar);
  return conexao;
});

/// Estado da conexão para o indicador "Tempo real / Reconectando / Desconectado".
final estadoConexaoTempoRealProvider = StreamProvider.autoDispose<EstadoConexao>(
  (ref) => ref.watch(conexaoTempoRealProvider).estados,
);

/// Ciclo de vida do WebSocket: conecta, mantém vivo com ping, reconecta com espera
/// crescente e, se o servidor recusar a sessão (1008), encerra a sessão do app.
final class ConexaoTempoReal {
  ConexaoTempoReal({
    required this._porta,
    required this._parametros,
    required this._token,
    required this._aoRecusarSessao,
  });

  final PortaTempoReal _porta;
  final ParametrosTempoReal _parametros;
  final String? Function() _token;
  final void Function() _aoRecusarSessao;

  final _eventos = StreamController<EventoTempoReal>.broadcast();
  final _reconexoes = StreamController<void>.broadcast();
  final _estados = StreamController<EstadoConexao>.broadcast();

  EstadoConexao _estado = EstadoConexao.desconectado;
  CanalTempoReal? _canal;
  StreamSubscription<String>? _assinatura;
  Timer? _ping;
  Timer? _espera;
  int _tentativas = 0;
  bool _encerrada = false;

  Stream<EventoTempoReal> get eventos => _eventos.stream;

  /// Avisa que a conexão voltou depois de cair: quem assina recarrega por REST
  /// o que pode ter perdido enquanto estava fora.
  Stream<void> get reconexoes => _reconexoes.stream;

  /// Começa pelo estado atual (lido no momento da assinatura) e segue com as mudanças.
  Stream<EstadoConexao> get estados {
    late final StreamController<EstadoConexao> saida;
    StreamSubscription<EstadoConexao>? mudancas;
    saida = StreamController<EstadoConexao>(
      onListen: () {
        saida.add(_estado);
        mudancas = _estados.stream.listen(saida.add, onDone: saida.close);
      },
      onCancel: () => mudancas?.cancel(),
    );
    return saida.stream;
  }

  EstadoConexao get estado => _estado;

  void iniciar() => unawaited(_conectar());

  Future<void> encerrar() async {
    _encerrada = true;
    _espera?.cancel();
    await _descartarCanal();
    _mudar(EstadoConexao.desconectado);
    await Future.wait([_eventos.close(), _reconexoes.close(), _estados.close()]);
  }

  Future<void> _conectar() async {
    final token = _token();
    if (token == null) return _mudar(EstadoConexao.desconectado);
    _mudar(_tentativas == 0 ? EstadoConexao.conectando : EstadoConexao.reconectando);
    try {
      final canal = await _porta.abrir(token);
      if (_encerrada) {
        await canal.fechar();
        return;
      }
      _aoAbrir(canal);
    } on SessaoRecusada {
      if (!_encerrada) _recusarSessao();
    } on Object {
      if (!_encerrada) _agendarReconexao();
    }
  }

  void _aoAbrir(CanalTempoReal canal) {
    final reconectou = _tentativas > 0;
    _tentativas = 0;
    _canal = canal;
    _assinatura = canal.mensagens.listen(_aoReceber, onDone: _aoFechar, onError: (Object _) {});
    _ping = Timer.periodic(_parametros.intervaloPing, (_) => canal.enviar(mensagemPing));
    _mudar(EstadoConexao.conectado);
    if (reconectou) _reconexoes.add(null);
  }

  void _aoReceber(String texto) {
    final evento = eventoDaMensagem(texto);
    if (evento != null) _eventos.add(evento);
  }

  void _aoFechar() {
    final codigo = _canal?.codigoFechamento;
    _ping?.cancel();
    _canal = null;
    _assinatura = null;
    if (_encerrada) return;
    if (codigo == codigoSessaoRecusada) return _recusarSessao();
    _agendarReconexao();
  }

  void _recusarSessao() {
    _mudar(EstadoConexao.desconectado);
    _aoRecusarSessao();
  }

  void _agendarReconexao() {
    final esperas = _parametros.esperasReconexao;
    final espera = esperas[min(_tentativas, esperas.length - 1)];
    _tentativas++;
    _mudar(EstadoConexao.reconectando);
    _espera = Timer(espera, () => unawaited(_conectar()));
  }

  Future<void> _descartarCanal() async {
    _ping?.cancel();
    final canal = _canal;
    _canal = null;
    // Sem `await` no cancel: o fim da assinatura não depende de o servidor responder.
    unawaited(_assinatura?.cancel());
    _assinatura = null;
    await canal?.fechar();
  }

  void _mudar(EstadoConexao novo) {
    if (novo == _estado) return;
    _estado = novo;
    if (!_estados.isClosed) _estados.add(novo);
  }
}

/// Decodifica `{tipo, ocorrido_em, dados}`; mensagem fora do formato é ignorada (`null`).
EventoTempoReal? eventoDaMensagem(String texto) {
  try {
    final json = jsonDecode(texto);
    if (json is! Map<String, Object?>) return null;
    final tipo = json['tipo'];
    final ocorridoEm = json['ocorrido_em'];
    final dados = json['dados'];
    if (tipo is! String || ocorridoEm is! String) return null;
    return EventoTempoReal(
      tipo: tipo,
      ocorridoEm: DateTime.parse(ocorridoEm),
      dados: dados is Map<String, Object?> ? dados : const {},
    );
  } on FormatException {
    return null;
  }
}
