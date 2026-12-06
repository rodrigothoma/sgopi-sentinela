import '../../../core/dominio/pagina.dart';
import '../../../core/http/json.dart';
import '../domain/medida.dart';

/// Converte o `MedidaProtetivaSchema` de `backend/src/adapters/inbound/http/medidas_router.py`.
/// `data_inicio` e `data_vencimento` são datas sem hora (`yyyy-MM-dd`).
abstract final class MedidaMapper {
  static Pagina<MedidaProtetiva> paginaDeJson(Json json) => Pagina(
    itens: lista(json, 'itens').map(deJson).toList(),
    total: campo<int>(json, 'total'),
    limite: campo<int>(json, 'limit'),
    deslocamento: campo<int>(json, 'offset'),
  );

  static MedidaProtetiva deJson(Json json) => MedidaProtetiva(
    id: campo<String>(json, 'id'),
    numero: campo<String>(json, 'numero_referencia'),
    ocorrenciaId: campo<String>(json, 'ocorrencia_id'),
    vitimaId: campo<String>(json, 'vitima_id'),
    agressorId: campo<String>(json, 'agressor_id'),
    tipos: [
      for (final codigo in campo<List<dynamic>>(json, 'tipos_restricao').cast<String>())
        TipoRestricao.deCodigo(codigo),
    ],
    dataInicio: data(json, 'data_inicio'),
    prazoDias: campo<int>(json, 'prazo_dias'),
    dataVencimento: data(json, 'data_vencimento'),
    diasRestantes: campo<int>(json, 'dias_restantes'),
    status: StatusMedida.deCodigo(campo<String>(json, 'status')),
    criadaEm: data(json, 'criada_em'),
    distanciaMinimaMetros: campoOpcional<int>(json, 'distancia_minima_metros'),
    condicoes: campoOpcional<String>(json, 'condicoes_especificas'),
    motivoRevogacao: campoOpcional<String>(json, 'motivo_revogacao'),
    justificativaRenovacao: campoOpcional<String>(json, 'justificativa_renovacao'),
  );

  static Json concessaoParaJson(DadosConcessao dados) {
    final condicoes = dados.condicoes?.trim() ?? '';
    final inicio = dados.dataInicio;
    return {
      'ocorrencia_id': dados.ocorrenciaId,
      'vitima_id': dados.vitimaId,
      'agressor_id': dados.agressorId,
      'tipos_restricao': [for (final t in dados.tipos) t.codigo],
      'prazo_dias': dados.prazoDias,
      if (inicio != null) 'data_inicio': diaParaApi(inicio),
      'distancia_minima_metros': ?dados.distanciaMinimaMetros,
      if (condicoes.isNotEmpty) 'condicoes_especificas': condicoes,
    };
  }

  /// Dia do calendário local, sem hora nem fuso.
  static String diaParaApi(DateTime dia) =>
      '${dia.year.toString().padLeft(4, '0')}-${_doisDigitos(dia.month)}-${_doisDigitos(dia.day)}';

  static String _doisDigitos(int n) => n.toString().padLeft(2, '0');
}
