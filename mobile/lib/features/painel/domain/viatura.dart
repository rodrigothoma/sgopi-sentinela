import '../../../core/dominio/enum_api.dart';
import '../../ocorrencias/domain/ocorrencia.dart';

/// Máquina de estados de `backend/src/domain/viatura/entity.py` (`SituacaoViatura`).
enum SituacaoViatura implements EnumApi {
  disponivel('DISPONIVEL'),
  emDeslocamento('EM_DESLOCAMENTO'),
  operando('OPERANDO'),
  indisponivel('INDISPONIVEL');

  const SituacaoViatura(this.codigo);

  @override
  final String codigo;

  static SituacaoViatura deCodigo(String codigo) => enumDeCodigo(values, codigo);

  /// Só Disponível ⇄ Indisponível é manual (`marcar_[in]disponivel`); as demais
  /// transições vêm do despacho, da chegada pelo GPS e do encerramento.
  bool get alternaDisponibilidade => this == disponivel || this == indisponivel;

  SituacaoViatura get alternada => this == disponivel ? indisponivel : disponivel;
}

enum SinalGps implements EnumApi {
  ok('OK'),
  semSinal('SEM_SINAL'),
  semPosicao('SEM_POSICAO');

  const SinalGps(this.codigo);

  @override
  final String codigo;

  static SinalGps deCodigo(String codigo) => enumDeCodigo(values, codigo);
}

/// Posição mais velha que isto não vale para sugestão nem despacho automático
/// (`telemetria_max_idade_segundos` em `backend/src/infrastructure/config/settings.py`).
const idadeMaximaPosicao = Duration(seconds: 60);

final class Viatura {
  const Viatura({
    required this.id,
    required this.prefixo,
    required this.placa,
    required this.situacao,
    required this.posicao,
    required this.posicaoRegistradaEm,
    required this.sinal,
    required this.versao,
    this.responsavel,
  });

  final String id;
  final String prefixo;
  final String placa;
  final SituacaoViatura situacao;
  final Coordenada? posicao;
  final DateTime? posicaoRegistradaEm;

  /// Como o backend calculou na última leitura; o painel recalcula com [sinalEm].
  final SinalGps sinal;
  final int versao;
  final String? responsavel;

  /// Mesma regra de `Viatura.sinal` no backend, avaliada no relógio do aparelho.
  SinalGps sinalEm(DateTime agora) {
    final registradaEm = posicaoRegistradaEm;
    if (posicao == null || registradaEm == null) return SinalGps.semPosicao;
    return agora.difference(registradaEm) > idadeMaximaPosicao ? SinalGps.semSinal : SinalGps.ok;
  }

  /// Aplica um evento de tempo real; campos ausentes no evento mantêm o valor atual.
  Viatura atualizada({
    SituacaoViatura? situacao,
    Coordenada? posicao,
    DateTime? registradaEm,
    SinalGps? sinal,
  }) => Viatura(
    id: id,
    prefixo: prefixo,
    placa: placa,
    situacao: situacao ?? this.situacao,
    posicao: posicao ?? this.posicao,
    posicaoRegistradaEm: registradaEm ?? posicaoRegistradaEm,
    sinal: sinal ?? this.sinal,
    versao: versao,
    responsavel: responsavel,
  );
}
