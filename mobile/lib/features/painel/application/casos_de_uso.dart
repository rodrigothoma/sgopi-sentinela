import '../domain/despacho.dart';
import '../domain/portas.dart';
import '../domain/viatura.dart';

/// UC02: emite a ordem de serviço para a viatura escolhida (sugerida ou manual).
class DespacharViatura {
  const DespacharViatura(this._repositorio);

  final RepositorioDespacho _repositorio;

  /// Lança [DespachoInvalido] antes da rede; recusas do backend chegam como `Falha`
  /// (ex.: 409 `despacho.viatura_indisponivel` se outra central despachou antes).
  Future<OrdemDespacho> executar({
    required String ocorrenciaId,
    required String viaturaId,
    String? observacoes,
  }) {
    final texto = observacoes?.trim() ?? '';
    if (texto.length > tamanhoMaximoObservacoes) {
      throw const DespachoInvalido(ErroDespacho.observacoesLongas);
    }
    return _repositorio.despachar(
      ocorrenciaId: ocorrenciaId,
      viaturaId: viaturaId,
      observacoes: texto.isEmpty ? null : texto,
    );
  }
}

/// Fecha o atendimento com o desfecho; o backend libera as viaturas envolvidas.
class EncerrarAtendimento {
  const EncerrarAtendimento(this._repositorio);

  final RepositorioDespacho _repositorio;

  Future<void> executar(String ocorrenciaId, String desfecho) {
    final erro = validarDesfecho(desfecho);
    if (erro != null) throw DespachoInvalido(erro);
    return _repositorio.encerrar(ocorrenciaId, desfecho.trim());
  }
}

/// Tira de serviço ou devolve ao serviço uma viatura parada (Disponível ⇄ Indisponível).
class AlterarDisponibilidade {
  const AlterarDisponibilidade(this._repositorio);

  final RepositorioFrota _repositorio;

  Future<Viatura> executar(Viatura viatura) {
    if (!viatura.situacao.alternaDisponibilidade) {
      throw const DespachoInvalido(ErroDespacho.situacaoNaoAlternavel);
    }
    return _repositorio.alterarSituacao(viatura.id, viatura.situacao.alternada);
  }
}
