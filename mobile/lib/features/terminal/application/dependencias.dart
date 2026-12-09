import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../domain/portas.dart';
import 'configurar_terminal.dart';

/// Portas ligadas em `lib/app/di.dart`.
final armazenamentoTerminalProvider = Provider<ArmazenamentoTerminal>(
  (ref) => throw PortaNaoConfigurada('ArmazenamentoTerminal'),
);

final repositorioTerminalProvider = Provider<RepositorioTerminal>(
  (ref) => throw PortaNaoConfigurada('RepositorioTerminal'),
);

final portaRastreamentoGpsProvider = Provider<PortaRastreamentoGps>(
  (ref) => throw PortaNaoConfigurada('PortaRastreamentoGps'),
);

final portaAlertaTerminalProvider = Provider<PortaAlertaTerminal>(
  (ref) => throw PortaNaoConfigurada('PortaAlertaTerminal'),
);

/// Intervalo de verificação do heartbeat (para reenviar a última posição se passar de 20 s).
final intervaloHeartbeatTerminalProvider = Provider<Duration>((ref) => const Duration(seconds: 5));

final configurarTerminalProvider = Provider<ConfigurarTerminal>(
  (ref) => ConfigurarTerminal(
    repositorio: ref.watch(repositorioTerminalProvider),
    armazenamento: ref.watch(armazenamentoTerminalProvider),
  ),
);
