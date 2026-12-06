import 'package:dio/dio.dart';

import '../../../core/dominio/pagina.dart';
import '../../../core/http/falhas_http.dart';
import '../../../core/http/json.dart';
import '../domain/inquerito.dart';
import '../domain/portas.dart';
import 'inquerito_mapper.dart';

const _base = '/v1/inqueritos';

final class RepositorioInqueritosHttp implements RepositorioInqueritos {
  RepositorioInqueritosHttp(this._http);

  final Dio _http;

  @override
  Future<Pagina<Inquerito>> listar(
    Set<StatusInquerito> status, {
    required int limite,
    required int deslocamento,
  }) => comFalhasTraduzidas(() async {
    final resposta = await _http.get<Json>(
      _base,
      queryParameters: {
        'limit': limite,
        'offset': deslocamento,
        if (status.isNotEmpty) 'status': [for (final s in status) s.codigo],
      },
    );
    return InqueritoMapper.paginaDeJson(resposta.data!);
  });

  @override
  Future<Inquerito> obter(String inqueritoId) =>
      _inquerito(() => _http.get<Json>('$_base/$inqueritoId'));

  @override
  Future<Inquerito> instaurar(String ementa, List<String> ocorrenciasIds) => _inquerito(
    () => _http.post<Json>(
      _base,
      data: {'ementa': ementa, 'ocorrencias_iniciais_ids': ocorrenciasIds},
    ),
  );

  @override
  Future<Inquerito> vincular(String inqueritoId, List<String> ocorrenciasIds) => _inquerito(
    () => _http.post<Json>(
      '$_base/$inqueritoId/ocorrencias',
      data: {'ocorrencias_ids': ocorrenciasIds},
    ),
  );

  @override
  Future<Inquerito> concluir(String inqueritoId, String relatorioFinal) => _inquerito(
    () =>
        _http.post<Json>('$_base/$inqueritoId/concluir', data: {'relatorio_final': relatorioFinal}),
  );

  Future<Inquerito> _inquerito(Future<Response<Json>> Function() requisicao) =>
      comFalhasTraduzidas(() async => InqueritoMapper.deJson((await requisicao()).data!));
}
