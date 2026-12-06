import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../domain/portas.dart';
import 'casos_de_uso.dart';

/// Porta de inquéritos. O adaptador é ligado em `lib/app/di.dart`.
final repositorioInqueritosProvider = Provider<RepositorioInqueritos>(
  (ref) => throw PortaNaoConfigurada('RepositorioInqueritos'),
);

final instaurarInqueritoProvider = Provider<InstaurarInquerito>(
  (ref) => InstaurarInquerito(ref.watch(repositorioInqueritosProvider)),
);

final vincularOcorrenciasProvider = Provider<VincularOcorrencias>(
  (ref) => VincularOcorrencias(ref.watch(repositorioInqueritosProvider)),
);

final concluirInqueritoProvider = Provider<ConcluirInquerito>(
  (ref) => ConcluirInquerito(ref.watch(repositorioInqueritosProvider)),
);
