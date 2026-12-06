import 'package:web_socket_channel/io.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../domain/tempo_real.dart';

/// Adaptador do WebSocket do backend. O JWT segue como segundo subprotocolo
/// (`Sec-WebSocket-Protocol: sgopi.bearer, <jwt>`), nunca na URL, como no web.
final class TempoRealWebSocket implements PortaTempoReal {
  const TempoRealWebSocket(this._url);

  final Uri _url;

  static const _prazoConexao = Duration(seconds: 10);

  @override
  Future<CanalTempoReal> abrir(String token) async {
    final canal = IOWebSocketChannel.connect(
      _url,
      protocols: [subprotocoloTempoReal, token],
      connectTimeout: _prazoConexao,
    );
    try {
      await canal.ready;
    } on WebSocketChannelException catch (erro) {
      if (handshakeRecusado(erro.inner)) throw const SessaoRecusada();
      rethrow;
    }
    return _CanalWebSocket(canal);
  }
}

/// O status da recusa só aparece no texto da exceção interna
/// ("... was not upgraded to websocket, HTTP status code: 403").
bool handshakeRecusado(Object? erro) =>
    erro != null && erro.toString().endsWith('status code: 403');

final class _CanalWebSocket implements CanalTempoReal {
  _CanalWebSocket(this._canal);

  final IOWebSocketChannel _canal;

  @override
  Stream<String> get mensagens => _canal.stream.where((m) => m is String).cast<String>();

  @override
  int? get codigoFechamento => _canal.closeCode;

  @override
  void enviar(String texto) => _canal.sink.add(texto);

  @override
  Future<void> fechar() async => _canal.sink.close();
}
