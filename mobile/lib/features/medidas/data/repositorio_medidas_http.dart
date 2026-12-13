import 'package:dio/dio.dart';

import '../../../core/dominio/pagina.dart';
import '../../../core/http/falhas_http.dart';
import '../../../core/http/json.dart';
import '../domain/medida.dart';
import '../domain/portas.dart';
import 'medida_mapper.dart';

const _base = '/v1/medidas-protetivas';

final class RepositorioMedidasHttp implements RepositorioMedidas {
  RepositorioMedidasHttp(this._http);

  final Dio _http;

  @override
  Future<Pagina<MedidaProtetiva>> listar(
    Set<StatusMedida> status, {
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
    return MedidaMapper.paginaDeJson(resposta.data!);
  });

  @override
  Future<MedidaProtetiva> conceder(DadosConcessao dados) =>
      _medida(() => _http.post<Json>(_base, data: MedidaMapper.concessaoParaJson(dados)));

  @override
  Future<MedidaProtetiva> renovar(String medidaId, int diasAdicionais, String justificativa) =>
      _medida(
        () => _http.post<Json>(
          '$_base/$medidaId/renovar',
          data: {'dias_adicionais': diasAdicionais, 'justificativa': justificativa},
        ),
      );

  @override
  Future<MedidaProtetiva> revogar(String medidaId, String motivo) =>
      _medida(() => _http.post<Json>('$_base/$medidaId/revogar', data: {'motivo': motivo}));

  Future<MedidaProtetiva> _medida(Future<Response<Json>> Function() requisicao) =>
      comFalhasTraduzidas(() async => MedidaMapper.deJson((await requisicao()).data!));
}
