import '../../ocorrencias/domain/ocorrencia.dart';
import '../../painel/domain/viatura.dart';
import 'terminal.dart';

/// Porta de armazenamento seguro da credencial de dispositivo do modo terminal.
abstract interface class ArmazenamentoTerminal {
  Future<ConfiguracaoTerminal?> carregar();

  Future<void> salvar(ConfiguracaoTerminal configuracao);

  Future<void> limpar();
}

/// Porta HTTP do modo terminal: emissão de credencial (com sessão do Operador/Supervisor)
/// e telemetria/ordem ativa (com `X-Credencial-Dispositivo`, sem login de usuário).
abstract interface class RepositorioTerminal {
  Future<String> emitirCredencial(String viaturaId);

  Future<Viatura> enviarPosicao({
    required ConfiguracaoTerminal configuracao,
    required Coordenada coordenada,
    required DateTime registradaEm,
  });

  /// `null` quando a viatura não possui ordem de despacho ativa (HTTP 204).
  Future<OrdemAtivaTerminal?> obterOrdemAtiva(ConfiguracaoTerminal configuracao);
}

/// Fluxo contínuo de coordenadas do aparelho (com suporte a serviço em primeiro plano no Android).
abstract interface class PortaRastreamentoGps {
  Stream<Coordenada> acompanhar({
    required String tituloNotificacao,
    required String textoNotificacao,
  });
}

/// Aviso sonoro e tátil na guarnição quando a viatura recebe ordem de despacho.
abstract interface class PortaAlertaTerminal {
  Future<void> alertarDespacho();
}
