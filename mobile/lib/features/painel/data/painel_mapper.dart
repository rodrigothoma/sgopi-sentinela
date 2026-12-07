import '../../../core/http/json.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../domain/despacho.dart';
import '../domain/viatura.dart';

/// Tradução dos schemas de `viaturas_router.py` (`ViaturaSchema`) e
/// `despacho_router.py` (`OrdemDespachoSchema`, `SugestoesSchema`).
abstract final class PainelMapper {
  static Viatura viaturaDeJson(Json json) {
    final latitude = campoOpcional<num>(json, 'latitude');
    final longitude = campoOpcional<num>(json, 'longitude');
    final registradaEm = campoOpcional<String>(json, 'posicao_registrada_em');
    return Viatura(
      id: campo<String>(json, 'id'),
      prefixo: campo<String>(json, 'prefixo'),
      placa: campo<String>(json, 'placa'),
      situacao: SituacaoViatura.deCodigo(campo<String>(json, 'situacao')),
      posicao: latitude == null || longitude == null
          ? null
          : Coordenada(latitude: latitude.toDouble(), longitude: longitude.toDouble()),
      posicaoRegistradaEm: registradaEm == null ? null : DateTime.parse(registradaEm),
      sinal: SinalGps.deCodigo(campo<String>(json, 'sinal')),
      versao: campo<int>(json, 'versao'),
      responsavel: campoOpcional<String>(json, 'responsavel'),
    );
  }

  /// Viaturas excluídas logicamente (`ativo = false`) não aparecem no painel.
  static bool ativa(Json json) => campoOpcional<bool>(json, 'ativo') ?? true;

  static OrdemDespacho ordemDeJson(Json json) => OrdemDespacho(
    id: campo<String>(json, 'id'),
    numero: campo<String>(json, 'numero'),
    ocorrenciaId: campo<String>(json, 'ocorrencia_id'),
    viaturaId: campo<String>(json, 'viatura_id'),
    criadaEm: data(json, 'criada_em'),
    ativa: campo<bool>(json, 'ativa'),
    apoio: campo<bool>(json, 'apoio'),
    observacoes: campoOpcional<String>(json, 'observacoes'),
  );

  static SugestoesDespacho sugestoesDeJson(Json json) => SugestoesDespacho(
    sugestoes: [
      for (final s in lista(json, 'sugestoes'))
        SugestaoViatura(
          viatura: viaturaDeJson(campo<Json>(s, 'viatura')),
          distanciaKm: numero(s, 'distancia_km'),
        ),
    ],
    semElegiveis: campo<bool>(json, 'sem_elegiveis'),
    disponiveisSemPosicao: lista(json, 'disponiveis_sem_posicao').map(viaturaDeJson).toList(),
  );
}
