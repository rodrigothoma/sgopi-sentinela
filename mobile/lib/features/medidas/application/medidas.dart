import 'package:riverpod/riverpod.dart';

import '../domain/medida.dart';
import 'dependencias.dart';

/// Maior página que o backend aceita: a lista inteira vem de uma vez, sem rolagem infinita.
const limiteListaMedidas = 100;

final medidasProvider =
    AsyncNotifierProvider.autoDispose<ControladorMedidas, List<MedidaProtetiva>>(
      ControladorMedidas.new,
    );

/// Medidas visíveis ao papel. O backend não tem `GET` de uma medida só, então o
/// detalhe lê daqui e os atos do Delegado trocam o item na lista.
class ControladorMedidas extends AsyncNotifier<List<MedidaProtetiva>> {
  @override
  Future<List<MedidaProtetiva>> build() async {
    final pagina = await ref
        .read(repositorioMedidasProvider)
        .listar(const {}, limite: limiteListaMedidas, deslocamento: 0);
    return pagina.itens;
  }

  MedidaProtetiva? medida(String id) => state.value?.where((m) => m.id == id).firstOrNull;

  /// Lança `MedidaInvalida` ou `Falha`.
  Future<MedidaProtetiva> conceder(DadosConcessao dados) async {
    final nova = await ref.read(concederMedidaProvider).executar(dados);
    final atual = state.value;
    if (atual != null) state = AsyncData([nova, ...atual]);
    return nova;
  }

  Future<void> renovar(String medidaId, int? dias, String justificativa) async =>
      _trocar(await ref.read(renovarMedidaProvider).executar(medidaId, dias, justificativa));

  Future<void> revogar(String medidaId, String motivo) async =>
      _trocar(await ref.read(revogarMedidaProvider).executar(medidaId, motivo));

  void _trocar(MedidaProtetiva nova) {
    final atual = state.value ?? const [];
    state = AsyncData([for (final m in atual) m.id == nova.id ? nova : m]);
  }
}
