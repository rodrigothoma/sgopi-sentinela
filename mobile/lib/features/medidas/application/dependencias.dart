import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../domain/portas.dart';
import 'casos_de_uso.dart';

/// Porta de medidas protetivas. O adaptador é ligado em `lib/app/di.dart`.
final repositorioMedidasProvider = Provider<RepositorioMedidas>(
  (ref) => throw PortaNaoConfigurada('RepositorioMedidas'),
);

final concederMedidaProvider = Provider<ConcederMedida>(
  (ref) => ConcederMedida(ref.watch(repositorioMedidasProvider)),
);

final renovarMedidaProvider = Provider<RenovarMedida>(
  (ref) => RenovarMedida(ref.watch(repositorioMedidasProvider)),
);

final revogarMedidaProvider = Provider<RevogarMedida>(
  (ref) => RevogarMedida(ref.watch(repositorioMedidasProvider)),
);
