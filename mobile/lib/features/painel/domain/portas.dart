import 'despacho.dart';
import 'viatura.dart';

/// `/v1/viaturas` (consultar: CONSULTAR_FROTA; alterar: GERIR_FROTA).
abstract interface class RepositorioFrota {
  /// Só as viaturas ativas (as excluídas logicamente ficam de fora).
  Future<List<Viatura>> listar();

  Future<Viatura> alterarSituacao(String viaturaId, SituacaoViatura situacao);
}

/// Despacho e acompanhamento do atendimento (RF02, UC02).
abstract interface class RepositorioDespacho {
  Future<SugestoesDespacho> sugestoes(String ocorrenciaId);

  Future<OrdemDespacho> despachar({
    required String ocorrenciaId,
    required String viaturaId,
    String? observacoes,
  });

  Future<List<OrdemDespacho>> ordensAtivas();

  /// EM_ATENDIMENTO → ENCERRADA; as viaturas das ordens ativas voltam a DISPONIVEL.
  Future<void> encerrar(String ocorrenciaId, String desfecho);
}
