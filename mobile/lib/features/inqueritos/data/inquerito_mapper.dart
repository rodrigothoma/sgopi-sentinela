import '../../../core/dominio/pagina.dart';
import '../../../core/http/json.dart';
import '../../ocorrencias/domain/enums.dart';
import '../domain/inquerito.dart';

/// Converte o `InqueritoSchema` de `backend/src/adapters/inbound/http/inqueritos_router.py`.
abstract final class InqueritoMapper {
  static Pagina<Inquerito> paginaDeJson(Json json) => Pagina(
    itens: lista(json, 'itens').map(deJson).toList(),
    total: campo<int>(json, 'total'),
    limite: campo<int>(json, 'limit'),
    deslocamento: campo<int>(json, 'offset'),
  );

  static Inquerito deJson(Json json) => Inquerito(
    id: campo<String>(json, 'id'),
    numero: campo<String>(json, 'numero'),
    ementa: campo<String>(json, 'ementa'),
    status: StatusInquerito.deCodigo(campo<String>(json, 'status')),
    dataAbertura: data(json, 'data_abertura'),
    ocorrencias: lista(json, 'ocorrencias').map(_ocorrenciaDeJson).toList(),
    relatorioFinal: campoOpcional<String>(json, 'relatorio_final'),
    concluidoEm: switch (campoOpcional<String>(json, 'concluido_em')) {
      final texto? => DateTime.parse(texto),
      null => null,
    },
  );

  static OcorrenciaDoInquerito _ocorrenciaDeJson(Json json) => OcorrenciaDoInquerito(
    id: campo<String>(json, 'id'),
    protocolo: campo<String>(json, 'numero_protocolo'),
    natureza: campo<String>(json, 'natureza'),
    localizacao: campo<String>(json, 'localizacao'),
    dataHoraFato: data(json, 'data_hora_fato'),
    status: StatusOcorrencia.deCodigo(campo<String>(json, 'status')),
  );
}
