/// Canal de tempo real do backend (`WS /v1/tempo-real`), o mesmo que o web usa.
///
/// O servidor só empurra eventos (`{tipo, ocorrido_em, dados}`); o que o cliente manda
/// serve apenas para manter a conexão viva. Regras espelhadas de
/// `backend/src/adapters/inbound/websocket/` e de `frontend/src/services/tempoRealService.ts`.
library;

/// Primeiro subprotocolo do handshake; o segundo é o próprio JWT (nunca vai na URL).
const subprotocoloTempoReal = 'sgopi.bearer';

/// Código com que o servidor fecha uma conexão já aberta quando a sessão vence
/// (`gerenciador_conexoes.py`); nesse caso não adianta reconectar.
const codigoSessaoRecusada = 1008;

/// Mensagem de keep-alive; o servidor também reconfere o prazo do token a cada uma.
const mensagemPing = 'ping';

/// Notícia de algo que mudou no sistema; os campos de [dados] dependem do [tipo]
/// (ex.: `PosicaoAtualizada` traz `viatura_id`, `latitude`, `longitude`...).
final class EventoTempoReal {
  const EventoTempoReal({required this.tipo, required this.ocorridoEm, required this.dados});

  final String tipo;
  final DateTime ocorridoEm;
  final Map<String, Object?> dados;
}

enum EstadoConexao { conectando, conectado, reconectando, desconectado }

/// Intervalos do cliente web: ping a cada 25 s e esperas crescentes entre tentativas.
final class ParametrosTempoReal {
  const ParametrosTempoReal({
    this.intervaloPing = const Duration(seconds: 25),
    this.esperasReconexao = const [
      Duration(seconds: 1),
      Duration(seconds: 2),
      Duration(seconds: 4),
      Duration(seconds: 8),
      Duration(seconds: 16),
      Duration(seconds: 30),
    ],
  });

  final Duration intervaloPing;

  /// Depois da última, as próximas tentativas repetem a última espera.
  final List<Duration> esperasReconexao;
}

/// Conexão já aberta; o fim de [mensagens] significa que ela caiu ou foi fechada.
abstract interface class CanalTempoReal {
  Stream<String> get mensagens;

  /// Código de fechamento enviado pelo servidor, disponível depois do fim de [mensagens].
  int? get codigoFechamento;

  void enviar(String texto);

  Future<void> fechar();
}

abstract interface class PortaTempoReal {
  /// Lança [SessaoRecusada] se o servidor recusar o token no handshake e qualquer outra
  /// exceção se a conexão falhar (servidor fora, rede ausente...).
  Future<CanalTempoReal> abrir(String token);
}

/// Token inválido ou usuário inativo: o backend fecha antes de aceitar
/// (`tempo_real_router.py`), o que chega ao cliente como HTTP 403 no handshake.
final class SessaoRecusada implements Exception {
  const SessaoRecusada();
}
