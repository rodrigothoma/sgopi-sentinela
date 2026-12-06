import '../../../core/dominio/enum_api.dart';

/// Situação jurídica da medida (`StatusMedida` em `backend/src/domain/medida_protetiva/entity.py`).
enum StatusMedida implements EnumApi {
  ativa('ATIVA'),
  renovada('RENOVADA'),
  revogada('REVOGADA'),
  expirada('EXPIRADA');

  const StatusMedida(this.codigo);

  @override
  final String codigo;

  static StatusMedida deCodigo(String codigo) => enumDeCodigo(values, codigo);

  /// Só a medida vigente pode ser renovada ou revogada (`ESTADOS_VIGENTES`).
  bool get vigente => this == ativa || this == renovada;
}

enum TipoRestricao implements EnumApi {
  afastamentoDoLar('AFASTAMENTO_DO_LAR'),
  proibicaoDeContato('PROIBICAO_DE_CONTATO'),
  limiteDistanciaMetros('LIMITE_DISTANCIA_METROS'),
  suspensaoPorteArmas('SUSPENSAO_PORTE_ARMAS'),
  outra('OUTRA');

  const TipoRestricao(this.codigo);

  @override
  final String codigo;

  static TipoRestricao deCodigo(String codigo) => enumDeCodigo(values, codigo);
}

/// Limites de `entity.py` (`PRAZO_MAXIMO_DIAS`, `PRORROGACAO_MAXIMA_DIAS`,
/// `TAMANHO_MINIMO_MOTIVO`) e dos requests de `medidas_router.py`.
const prazoMaximoDias = 730;
const prorrogacaoMaximaDias = 365;
const tamanhoMinimoMotivo = 10;
const tamanhoMaximoTextoMedida = 2000;
const distanciaMinimaPermitida = 10;
const distanciaMaximaPermitida = 50000;

/// Alerta de vencimento do UC12: faltam até 3 dias (72 h).
const diasAlertaVencimento = 3;

final class MedidaProtetiva {
  const MedidaProtetiva({
    required this.id,
    required this.numero,
    required this.ocorrenciaId,
    required this.vitimaId,
    required this.agressorId,
    required this.tipos,
    required this.dataInicio,
    required this.prazoDias,
    required this.dataVencimento,
    required this.diasRestantes,
    required this.status,
    required this.criadaEm,
    this.distanciaMinimaMetros,
    this.condicoes,
    this.motivoRevogacao,
    this.justificativaRenovacao,
  });

  final String id;
  final String numero;
  final String ocorrenciaId;
  final String vitimaId;
  final String agressorId;
  final List<TipoRestricao> tipos;
  final DateTime dataInicio;
  final int prazoDias;
  final DateTime dataVencimento;
  final int diasRestantes;
  final StatusMedida status;
  final DateTime criadaEm;
  final int? distanciaMinimaMetros;
  final String? condicoes;
  final String? motivoRevogacao;
  final String? justificativaRenovacao;

  bool get venceEmBreve => status.vigente && diasRestantes <= diasAlertaVencimento;
}

enum ErroMedida {
  semOcorrencia,
  semVitima,
  semAgressor,
  vitimaIgualAgressor,
  semRestricao,
  prazoInvalido,
  distanciaInvalida,
  condicoesLongas,
  diasAdicionaisInvalidos,
  textoCurto,
  textoLongo,
}

final class MedidaInvalida implements Exception {
  const MedidaInvalida(this.erros);

  final Set<ErroMedida> erros;
}

/// O que o Delegado preenche para conceder a medida (`ConcederMedidaRequest`).
final class DadosConcessao {
  const DadosConcessao({
    required this.ocorrenciaId,
    required this.vitimaId,
    required this.agressorId,
    required this.tipos,
    required this.prazoDias,
    this.dataInicio,
    this.distanciaMinimaMetros,
    this.condicoes,
  });

  final String? ocorrenciaId;
  final String? vitimaId;
  final String? agressorId;
  final Set<TipoRestricao> tipos;
  final int? prazoDias;
  final DateTime? dataInicio;
  final int? distanciaMinimaMetros;
  final String? condicoes;

  Set<ErroMedida> validar() {
    final prazo = prazoDias;
    final distancia = distanciaMinimaMetros;
    return {
      if (ocorrenciaId == null) ErroMedida.semOcorrencia,
      if (vitimaId == null) ErroMedida.semVitima,
      if (agressorId == null) ErroMedida.semAgressor,
      if (vitimaId != null && vitimaId == agressorId) ErroMedida.vitimaIgualAgressor,
      if (tipos.isEmpty) ErroMedida.semRestricao,
      if (prazo == null || prazo < 1 || prazo > prazoMaximoDias) ErroMedida.prazoInvalido,
      if (distancia != null &&
          (distancia < distanciaMinimaPermitida || distancia > distanciaMaximaPermitida))
        ErroMedida.distanciaInvalida,
      if ((condicoes?.trim().length ?? 0) > tamanhoMaximoTextoMedida) ErroMedida.condicoesLongas,
    };
  }
}

/// Justificativa da renovação e motivo da revogação: 10 a 2000 caracteres.
ErroMedida? validarTextoMedida(String texto) {
  final aparado = texto.trim();
  if (aparado.length < tamanhoMinimoMotivo) return ErroMedida.textoCurto;
  if (aparado.length > tamanhoMaximoTextoMedida) return ErroMedida.textoLongo;
  return null;
}

/// Chips da lista; o filtro é aplicado sobre a página já carregada.
enum FiltroMedidas {
  vigentes({StatusMedida.ativa, StatusMedida.renovada}),
  revogadas({StatusMedida.revogada}),
  expiradas({StatusMedida.expirada}),
  todas({});

  const FiltroMedidas(this.status);

  /// Vazio significa todas.
  final Set<StatusMedida> status;

  bool aceita(MedidaProtetiva medida) => status.isEmpty || status.contains(medida.status);
}
