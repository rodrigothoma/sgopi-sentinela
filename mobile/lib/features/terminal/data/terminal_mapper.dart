import '../../../core/http/json.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../domain/terminal.dart';

/// Tradução entre JSON e entidades do modo terminal.
abstract final class TerminalMapper {
  static ConfiguracaoTerminal configuracaoDeJson(Json json) => ConfiguracaoTerminal(
    viaturaId: campo<String>(json, 'viatura_id'),
    prefixo: campo<String>(json, 'prefixo'),
    placa: campo<String>(json, 'placa'),
    credencial: campo<String>(json, 'credencial'),
  );

  static Json configuracaoParaJson(ConfiguracaoTerminal c) => {
    'viatura_id': c.viaturaId,
    'prefixo': c.prefixo,
    'placa': c.placa,
    'credencial': c.credencial,
  };

  static String credencialDeJson(Json json) => campo<String>(json, 'credencial');

  /// Espelha `OrdemAtivaSchema` de `backend/src/adapters/inbound/http/v1/viaturas_router.py`.
  static OrdemAtivaTerminal ordemAtivaDeJson(Json json) => OrdemAtivaTerminal(
    ordemId: campo<String>(json, 'ordem_id'),
    numeroOrdem: campo<String>(json, 'numero_ordem'),
    ocorrenciaId: campo<String>(json, 'ocorrencia_id'),
    numeroProtocolo: campo<String>(json, 'numero_protocolo'),
    natureza: campo<String>(json, 'natureza'),
    localizacao: campo<String>(json, 'localizacao'),
    coordenada: Coordenada(
      latitude: numero(json, 'latitude'),
      longitude: numero(json, 'longitude'),
    ),
    prioridade: PrioridadeOcorrencia.deCodigo(campo<String>(json, 'prioridade')),
    observacoes: campoOpcional<String>(json, 'observacoes'),
    apoio: campo<bool>(json, 'apoio'),
    criadaEm: data(json, 'criada_em'),
  );
}
