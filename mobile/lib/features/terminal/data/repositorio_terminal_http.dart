import 'package:dio/dio.dart';

import '../../../core/http/falhas_http.dart';
import '../../../core/http/json.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../painel/data/painel_mapper.dart';
import '../../painel/domain/viatura.dart';
import '../domain/portas.dart';
import '../domain/terminal.dart';
import 'terminal_mapper.dart';

/// Adaptador HTTP do terminal da viatura.
///
/// Usa [_dioAutenticado] (Bearer do Operador/Supervisor) apenas para emitir a credencial;
/// as rotas de telemetria usam [_dioTelemetria] (sem Bearer, apenas `X-Credencial-Dispositivo`).
final class RepositorioTerminalHttp implements RepositorioTerminal {
  RepositorioTerminalHttp({required this.dioAutenticado, required this.dioTelemetria});

  final Dio dioAutenticado;
  final Dio dioTelemetria;

  @override
  Future<String> emitirCredencial(String viaturaId) => comFalhasTraduzidas(() async {
    final resposta = await dioAutenticado.post<Json>(
      '/v1/viaturas/$viaturaId/credencial-telemetria',
    );
    return TerminalMapper.credencialDeJson(resposta.data!);
  });

  @override
  Future<Viatura> enviarPosicao({
    required ConfiguracaoTerminal configuracao,
    required Coordenada coordenada,
    required DateTime registradaEm,
  }) => comFalhasTraduzidas(() async {
    final resposta = await dioTelemetria.post<Json>(
      '/v1/telemetria/posicoes',
      data: {
        'viatura_id': configuracao.viaturaId,
        'latitude': coordenada.latitude,
        'longitude': coordenada.longitude,
        'registrada_em': dataParaApi(registradaEm),
      },
      options: Options(headers: {cabecalhoCredencialDispositivo: configuracao.credencial}),
    );
    return PainelMapper.viaturaDeJson(resposta.data!);
  });

  @override
  Future<OrdemAtivaTerminal?> obterOrdemAtiva(ConfiguracaoTerminal configuracao) =>
      comFalhasTraduzidas(() async {
        final resposta = await dioTelemetria.get<Object?>(
          '/v1/telemetria/ordem-ativa',
          queryParameters: {'viatura_id': configuracao.viaturaId},
          options: Options(headers: {cabecalhoCredencialDispositivo: configuracao.credencial}),
        );
        if (resposta.statusCode == 204 || resposta.data == null) return null;
        return TerminalMapper.ordemAtivaDeJson(resposta.data! as Json);
      });
}
