import 'package:dio/dio.dart';

import '../../../core/http/falhas_http.dart';
import '../../../core/http/json.dart';
import '../domain/despacho.dart';
import '../domain/portas.dart';
import '../domain/viatura.dart';
import 'painel_mapper.dart';

final class RepositorioFrotaHttp implements RepositorioFrota {
  RepositorioFrotaHttp(this._http);

  final Dio _http;

  @override
  Future<List<Viatura>> listar() => comFalhasTraduzidas(() async {
    final resposta = await _http.get<List<Object?>>('/v1/viaturas');
    return [
      for (final item in resposta.data!.cast<Json>())
        if (PainelMapper.ativa(item)) PainelMapper.viaturaDeJson(item),
    ];
  });

  @override
  Future<Viatura> alterarSituacao(String viaturaId, SituacaoViatura situacao) =>
      comFalhasTraduzidas(() async {
        final resposta = await _http.patch<Json>(
          '/v1/viaturas/$viaturaId/situacao',
          data: {'situacao': situacao.codigo},
        );
        return PainelMapper.viaturaDeJson(resposta.data!);
      });
}

final class RepositorioDespachoHttp implements RepositorioDespacho {
  RepositorioDespachoHttp(this._http);

  final Dio _http;

  @override
  Future<SugestoesDespacho> sugestoes(String ocorrenciaId) => comFalhasTraduzidas(() async {
    final resposta = await _http.get<Json>('/v1/ocorrencias/$ocorrenciaId/sugestoes-viaturas');
    return PainelMapper.sugestoesDeJson(resposta.data!);
  });

  @override
  Future<OrdemDespacho> despachar({
    required String ocorrenciaId,
    required String viaturaId,
    String? observacoes,
  }) => comFalhasTraduzidas(() async {
    final resposta = await _http.post<Json>(
      '/v1/despachos',
      data: {'ocorrencia_id': ocorrenciaId, 'viatura_id': viaturaId, 'observacoes': ?observacoes},
    );
    return PainelMapper.ordemDeJson(resposta.data!);
  });

  @override
  Future<List<OrdemDespacho>> ordensAtivas() => comFalhasTraduzidas(() async {
    final resposta = await _http.get<List<Object?>>(
      '/v1/despachos',
      queryParameters: {'somente_ativas': true},
    );
    return resposta.data!.cast<Json>().map(PainelMapper.ordemDeJson).toList();
  });

  @override
  Future<void> encerrar(String ocorrenciaId, String desfecho) => comFalhasTraduzidas(
    () => _http.post<Json>('/v1/ocorrencias/$ocorrenciaId/encerrar', data: {'desfecho': desfecho}),
  );
}
