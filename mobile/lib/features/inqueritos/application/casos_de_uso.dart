import '../domain/inquerito.dart';
import '../domain/portas.dart';

/// UC08: o Delegado instaura o inquérito com a ementa e, se quiser, as primeiras ocorrências.
class InstaurarInquerito {
  const InstaurarInquerito(this._repositorio);

  final RepositorioInqueritos _repositorio;

  Future<Inquerito> executar(String ementa, List<String> ocorrenciasIds) {
    final erro = validarEmenta(ementa);
    if (erro != null) throw InqueritoInvalido(erro);
    return _repositorio.instaurar(ementa.trim(), ocorrenciasIds.toSet().toList());
  }
}

/// Junta ocorrências validadas a um inquérito em andamento.
class VincularOcorrencias {
  const VincularOcorrencias(this._repositorio);

  final RepositorioInqueritos _repositorio;

  Future<Inquerito> executar(Inquerito inquerito, List<String> ocorrenciasIds) {
    final novas = ocorrenciasIds.toSet()..removeAll(inquerito.ocorrencias.map((o) => o.id));
    if (novas.isEmpty) throw const InqueritoInvalido(ErroInquerito.semOcorrencias);
    return _repositorio.vincular(inquerito.id, novas.toList());
  }
}

/// Encerra o inquérito com o relatório final; depois disso ele não muda mais.
class ConcluirInquerito {
  const ConcluirInquerito(this._repositorio);

  final RepositorioInqueritos _repositorio;

  Future<Inquerito> executar(String inqueritoId, String relatorio) {
    final erro = validarRelatorio(relatorio);
    if (erro != null) throw InqueritoInvalido(erro);
    return _repositorio.concluir(inqueritoId, relatorio.trim());
  }
}
