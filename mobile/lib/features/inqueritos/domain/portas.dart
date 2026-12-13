import '../../../core/dominio/pagina.dart';
import 'inquerito.dart';

abstract interface class RepositorioInqueritos {
  /// [status] vazio lista todos.
  Future<Pagina<Inquerito>> listar(
    Set<StatusInquerito> status, {
    required int limite,
    required int deslocamento,
  });

  Future<Inquerito> obter(String inqueritoId);

  Future<Inquerito> instaurar(String ementa, List<String> ocorrenciasIds);

  /// Só ocorrências `VALIDADA` e fora de outro inquérito; o backend recusa as demais com 409.
  Future<Inquerito> vincular(String inqueritoId, List<String> ocorrenciasIds);

  Future<Inquerito> concluir(String inqueritoId, String relatorioFinal);
}
