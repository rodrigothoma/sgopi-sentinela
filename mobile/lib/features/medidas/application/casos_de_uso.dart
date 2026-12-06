import '../domain/medida.dart';
import '../domain/portas.dart';

/// UC12: o Delegado concede a medida protetiva a uma vítima da ocorrência.
class ConcederMedida {
  const ConcederMedida(this._repositorio);

  final RepositorioMedidas _repositorio;

  Future<MedidaProtetiva> executar(DadosConcessao dados) {
    final erros = dados.validar();
    if (erros.isNotEmpty) throw MedidaInvalida(erros);
    return _repositorio.conceder(dados);
  }
}

/// Prorroga uma medida vigente por mais [diasAdicionais], com justificativa.
class RenovarMedida {
  const RenovarMedida(this._repositorio);

  final RepositorioMedidas _repositorio;

  Future<MedidaProtetiva> executar(String medidaId, int? diasAdicionais, String justificativa) {
    final erros = {
      if (diasAdicionais == null || diasAdicionais < 1 || diasAdicionais > prorrogacaoMaximaDias)
        ErroMedida.diasAdicionaisInvalidos,
      ?validarTextoMedida(justificativa),
    };
    if (erros.isNotEmpty) throw MedidaInvalida(erros);
    return _repositorio.renovar(medidaId, diasAdicionais!, justificativa.trim());
  }
}

/// Revoga uma medida vigente; o motivo fica registrado e a medida não volta a valer.
class RevogarMedida {
  const RevogarMedida(this._repositorio);

  final RepositorioMedidas _repositorio;

  Future<MedidaProtetiva> executar(String medidaId, String motivo) {
    final erro = validarTextoMedida(motivo);
    if (erro != null) throw MedidaInvalida({erro});
    return _repositorio.revogar(medidaId, motivo.trim());
  }
}
