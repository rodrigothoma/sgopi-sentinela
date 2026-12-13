import '../../../core/dominio/pagina.dart';
import 'medida.dart';

abstract interface class RepositorioMedidas {
  /// [status] vazio lista todas.
  Future<Pagina<MedidaProtetiva>> listar(
    Set<StatusMedida> status, {
    required int limite,
    required int deslocamento,
  });

  /// Recebe dados já validados ([DadosConcessao.validar] vazio).
  Future<MedidaProtetiva> conceder(DadosConcessao dados);

  Future<MedidaProtetiva> renovar(String medidaId, int diasAdicionais, String justificativa);

  Future<MedidaProtetiva> revogar(String medidaId, String motivo);
}
