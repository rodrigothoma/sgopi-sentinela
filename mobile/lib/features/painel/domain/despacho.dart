import 'viatura.dart';

/// Limites de `backend/src/adapters/inbound/http/v1/despacho_router.py`
/// (`DespacharRequest.observacoes` e `EncerrarRequest.desfecho`).
const tamanhoMaximoObservacoes = 2000;
const tamanhoMaximoDesfecho = 4000;

/// Ordem de serviço `OD-AAAA-NNNNNN`; a de [apoio] é a segunda viatura numa
/// ocorrência que já estava em atendimento.
final class OrdemDespacho {
  const OrdemDespacho({
    required this.id,
    required this.numero,
    required this.ocorrenciaId,
    required this.viaturaId,
    required this.criadaEm,
    required this.ativa,
    required this.apoio,
    this.observacoes,
  });

  final String id;
  final String numero;
  final String ocorrenciaId;
  final String viaturaId;
  final DateTime criadaEm;
  final bool ativa;
  final bool apoio;
  final String? observacoes;
}

final class SugestaoViatura {
  const SugestaoViatura({required this.viatura, required this.distanciaKm});

  final Viatura viatura;
  final double distanciaKm;
}

/// Resposta de `GET /v1/ocorrencias/{id}/sugestoes-viaturas`: as mais próximas com GPS
/// válido; sem nenhuma ([semElegiveis]), as disponíveis sem posição recente podem ser
/// despachadas manualmente (RNF04, UC02 exceção I).
final class SugestoesDespacho {
  const SugestoesDespacho({
    required this.sugestoes,
    required this.semElegiveis,
    required this.disponiveisSemPosicao,
  });

  final List<SugestaoViatura> sugestoes;
  final bool semElegiveis;
  final List<Viatura> disponiveisSemPosicao;
}

enum ErroDespacho { observacoesLongas, desfechoVazio, desfechoLongo, situacaoNaoAlternavel }

/// Pedido recusado antes de ir ao backend; o backend aplica as mesmas regras.
final class DespachoInvalido implements Exception {
  const DespachoInvalido(this.erro);

  final ErroDespacho erro;
}

/// `ocorrencia.desfecho_vazio` no domínio do backend.
ErroDespacho? validarDesfecho(String desfecho) {
  final texto = desfecho.trim();
  if (texto.isEmpty) return ErroDespacho.desfechoVazio;
  if (texto.length > tamanhoMaximoDesfecho) return ErroDespacho.desfechoLongo;
  return null;
}
