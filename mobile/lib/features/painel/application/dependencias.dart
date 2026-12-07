import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../domain/despacho.dart';
import '../domain/portas.dart';
import 'casos_de_uso.dart';

/// Portas do painel. Os adaptadores são ligados em `lib/app/di.dart`.
final repositorioFrotaProvider = Provider<RepositorioFrota>(
  (ref) => throw PortaNaoConfigurada('RepositorioFrota'),
);

final repositorioDespachoProvider = Provider<RepositorioDespacho>(
  (ref) => throw PortaNaoConfigurada('RepositorioDespacho'),
);

final despacharViaturaProvider = Provider<DespacharViatura>(
  (ref) => DespacharViatura(ref.watch(repositorioDespachoProvider)),
);

final encerrarAtendimentoProvider = Provider<EncerrarAtendimento>(
  (ref) => EncerrarAtendimento(ref.watch(repositorioDespachoProvider)),
);

final alterarDisponibilidadeProvider = Provider<AlterarDisponibilidade>(
  (ref) => AlterarDisponibilidade(ref.watch(repositorioFrotaProvider)),
);

/// Viaturas sugeridas para uma ocorrência; recarregada ao reabrir a tela de despacho.
final sugestoesProvider = FutureProvider.autoDispose.family<SugestoesDespacho, String>(
  (ref, ocorrenciaId) => ref.read(repositorioDespachoProvider).sugestoes(ocorrenciaId),
);
