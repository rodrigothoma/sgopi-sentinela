import '../../painel/domain/viatura.dart';
import '../domain/portas.dart';
import '../domain/terminal.dart';

/// Caso de uso: configura o aparelho como terminal de uma viatura.
///
/// Requisita a credencial `X-Credencial-Dispositivo` com a sessão atual do
/// Operador/Supervisor e persiste os dados no armazenamento seguro.
final class ConfigurarTerminal {
  const ConfigurarTerminal({required this.repositorio, required this.armazenamento});

  final RepositorioTerminal repositorio;
  final ArmazenamentoTerminal armazenamento;

  Future<ConfiguracaoTerminal> executar(Viatura viatura) async {
    final credencial = await repositorio.emitirCredencial(viatura.id);
    final configuracao = ConfiguracaoTerminal(
      viaturaId: viatura.id,
      prefixo: viatura.prefixo,
      placa: viatura.placa,
      credencial: credencial,
    );
    await armazenamento.salvar(configuracao);
    return configuracao;
  }
}
