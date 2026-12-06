import '../../../core/dominio/enum_api.dart';
import '../../ocorrencias/domain/enums.dart';

/// Ciclo de vida do inquérito (`StatusInquerito` em `backend/src/domain/inquerito/entity.py`).
enum StatusInquerito implements EnumApi {
  emAndamento('EM_ANDAMENTO'),
  concluido('CONCLUIDO'),
  arquivado('ARQUIVADO');

  const StatusInquerito(this.codigo);

  @override
  final String codigo;

  static StatusInquerito deCodigo(String codigo) => enumDeCodigo(values, codigo);

  /// Só o inquérito em andamento recebe ocorrências e pode ser concluído (`MAQUINA_INQUERITO`).
  bool get aceitaAlteracao => this == emAndamento;
}

/// Mínimo da ementa e do relatório final (`TAMANHO_MINIMO_TEXTO` no backend) e os máximos
/// de `InstaurarInqueritoRequest`/`ConcluirInqueritoRequest` em `inqueritos_router.py`.
const tamanhoMinimoTextoInquerito = 10;
const tamanhoMaximoEmenta = 5000;
const tamanhoMaximoRelatorio = 10000;

final class OcorrenciaDoInquerito {
  const OcorrenciaDoInquerito({
    required this.id,
    required this.protocolo,
    required this.natureza,
    required this.localizacao,
    required this.dataHoraFato,
    required this.status,
  });

  final String id;
  final String protocolo;
  final String natureza;
  final String localizacao;
  final DateTime dataHoraFato;
  final StatusOcorrencia status;
}

final class Inquerito {
  const Inquerito({
    required this.id,
    required this.numero,
    required this.ementa,
    required this.status,
    required this.dataAbertura,
    required this.ocorrencias,
    this.relatorioFinal,
    this.concluidoEm,
  });

  final String id;
  final String numero;
  final String ementa;
  final StatusInquerito status;
  final DateTime dataAbertura;
  final List<OcorrenciaDoInquerito> ocorrencias;
  final String? relatorioFinal;
  final DateTime? concluidoEm;
}

enum ErroInquerito { ementaCurta, ementaLonga, relatorioCurto, relatorioLongo, semOcorrencias }

final class InqueritoInvalido implements Exception {
  const InqueritoInvalido(this.erro);

  final ErroInquerito erro;
}

ErroInquerito? validarEmenta(String ementa) => _validarTexto(
  ementa,
  maximo: tamanhoMaximoEmenta,
  curto: ErroInquerito.ementaCurta,
  longo: ErroInquerito.ementaLonga,
);

ErroInquerito? validarRelatorio(String relatorio) => _validarTexto(
  relatorio,
  maximo: tamanhoMaximoRelatorio,
  curto: ErroInquerito.relatorioCurto,
  longo: ErroInquerito.relatorioLongo,
);

ErroInquerito? _validarTexto(
  String texto, {
  required int maximo,
  required ErroInquerito curto,
  required ErroInquerito longo,
}) {
  final aparado = texto.trim();
  if (aparado.length < tamanhoMinimoTextoInquerito) return curto;
  if (aparado.length > maximo) return longo;
  return null;
}

/// Chips da lista; o filtro é aplicado sobre a página já carregada.
enum FiltroInqueritos {
  emAndamento({StatusInquerito.emAndamento}),
  concluidos({StatusInquerito.concluido}),
  arquivados({StatusInquerito.arquivado}),
  todos({});

  const FiltroInqueritos(this.status);

  /// Vazio significa todos.
  final Set<StatusInquerito> status;

  bool aceita(Inquerito inquerito) => status.isEmpty || status.contains(inquerito.status);
}
