import 'package:riverpod/riverpod.dart';

import '../domain/inquerito.dart';
import 'dependencias.dart';

/// Maior página que o backend aceita: a lista inteira vem de uma vez, sem rolagem infinita.
const limiteListaCartorio = 100;

/// Inquéritos visíveis ao papel, os mais recentes primeiro (ordem do backend).
final listaInqueritosProvider = FutureProvider.autoDispose<List<Inquerito>>((ref) async {
  final pagina = await ref
      .read(repositorioInqueritosProvider)
      .listar(const {}, limite: limiteListaCartorio, deslocamento: 0);
  return pagina.itens;
});

final detalheInqueritoProvider = AsyncNotifierProvider.family<DetalheInquerito, Inquerito, String>(
  DetalheInquerito.new,
  isAutoDispose: true,
);

/// Detalhe de um inquérito e os atos do Delegado sobre ele.
class DetalheInquerito extends AsyncNotifier<Inquerito> {
  DetalheInquerito(this.inqueritoId);

  final String inqueritoId;

  @override
  Future<Inquerito> build() => ref.read(repositorioInqueritosProvider).obter(inqueritoId);

  /// Lança `InqueritoInvalido` ou `Falha` (ex.: ocorrência já vinculada a outro inquérito).
  Future<void> vincular(List<String> ocorrenciasIds) async {
    final atual = state.value;
    if (atual == null) return;
    _aplicar(await ref.read(vincularOcorrenciasProvider).executar(atual, ocorrenciasIds));
  }

  Future<void> concluir(String relatorio) async =>
      _aplicar(await ref.read(concluirInqueritoProvider).executar(inqueritoId, relatorio));

  void _aplicar(Inquerito inquerito) {
    state = AsyncData(inquerito);
    ref.invalidate(listaInqueritosProvider);
  }
}
