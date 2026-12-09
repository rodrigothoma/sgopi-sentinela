import 'arquivo_evidencia.dart';
import 'enums.dart';
import 'item_apreendido.dart';

final class Coordenada {
  const Coordenada({required this.latitude, required this.longitude});

  final double latitude;
  final double longitude;

  bool get valida => latitude >= -90 && latitude <= 90 && longitude >= -180 && longitude <= 180;
}

/// Pessoa qualificada na ocorrência. [id] só existe depois de persistida.
final class Envolvido {
  const Envolvido({
    required this.nome,
    required this.tipo,
    this.id,
    this.documento,
    this.email,
    this.telefone,
  });

  final String? id;
  final String nome;
  final TipoEnvolvido tipo;
  final String? documento;
  final String? email;
  final String? telefone;
}

final class Tipificacao {
  const Tipificacao({required this.artigo, required this.descricao});

  final String artigo;
  final String descricao;
}

/// Arquivo já vinculado à ocorrência, com hash SHA-256 calculado pelo backend.
final class Evidencia {
  const Evidencia({
    required this.id,
    required this.nomeOriginal,
    required this.formato,
    required this.tamanhoBytes,
    required this.hashSha256,
    required this.enviadaEm,
  });

  final String id;
  final String nomeOriginal;
  final String formato;
  final int tamanhoBytes;
  final String hashSha256;
  final DateTime enviadaEm;

  /// Fotos abrem no visualizador em tela cheia; PDFs abrem no leitor do sistema.
  bool get ehImagem => FormatoEvidencia.doCodigo(formato)?.ehImagem ?? false;

  bool get ehPdf => FormatoEvidencia.doCodigo(formato) == FormatoEvidencia.pdf;
}

/// Entrada do histórico append-only de status (`historico_status_ocorrencia`).
final class RegistroHistoricoStatus {
  const RegistroHistoricoStatus({
    required this.para,
    required this.em,
    required this.porId,
    this.de,
    this.justificativa,
  });

  final StatusOcorrencia? de;
  final StatusOcorrencia para;
  final DateTime em;
  final String porId;
  final String? justificativa;
}

class OcorrenciaResumo {
  const OcorrenciaResumo({
    required this.id,
    required this.numeroProtocolo,
    required this.natureza,
    required this.localizacao,
    required this.coordenada,
    required this.status,
    required this.prioridade,
    required this.dataHoraFato,
    required this.criadaEm,
    required this.atualizadaEm,
    required this.agentePolicialId,
    required this.versao,
    this.origem = OrigemOcorrencia.policial,
  });

  final String id;
  final String numeroProtocolo;
  final String natureza;
  final String localizacao;
  final Coordenada coordenada;
  final StatusOcorrencia status;
  final PrioridadeOcorrencia prioridade;
  final DateTime dataHoraFato;
  final DateTime criadaEm;
  final DateTime atualizadaEm;
  final String agentePolicialId;
  final int versao;
  final OrigemOcorrencia origem;

  /// Comunicações públicas não têm Agente autor para corrigir a narrativa
  /// (`backend/src/domain/ocorrencia/entity.py`, `ocorrencia.publica_nao_devolvivel`).
  bool get permiteDevolucao => origem != OrigemOcorrencia.publica;
}

final class OcorrenciaDetalhe extends OcorrenciaResumo {
  const OcorrenciaDetalhe({
    required super.id,
    required super.numeroProtocolo,
    required super.natureza,
    required super.localizacao,
    required super.coordenada,
    required super.status,
    required super.prioridade,
    required super.dataHoraFato,
    required super.criadaEm,
    required super.atualizadaEm,
    required super.agentePolicialId,
    required super.versao,
    super.origem,
    required this.descricao,
    required this.envolvidos,
    required this.tipificacoes,
    required this.evidencias,
    required this.historico,
    this.itensApreendidos = const [],
    this.justificativaRevisao,
    this.hashNarrativa,
    this.narrativaIntegra,
  });

  final String descricao;
  final List<Envolvido> envolvidos;
  final List<Tipificacao> tipificacoes;
  final List<Evidencia> evidencias;
  final List<ItemApreendido> itensApreendidos;
  final List<RegistroHistoricoStatus> historico;

  /// Motivo da última devolução/rejeição escrito pelo Delegado.
  final String? justificativaRevisao;

  /// SHA-256 da narrativa, gravado quando o Delegado valida (RNF03).
  final String? hashNarrativa;

  /// Resultado da conferência criptográfica do backend: `true` íntegra, `false` adulterada.
  final bool? narrativaIntegra;
}

/// Comprovante devolvido ao registrar (UC01): protocolo para o cidadão e o Agente.
final class ProtocoloRegistrado {
  const ProtocoloRegistrado({
    required this.ocorrenciaId,
    required this.numeroProtocolo,
    required this.status,
    required this.criadaEm,
  });

  final String ocorrenciaId;
  final String numeroProtocolo;
  final StatusOcorrencia status;
  final DateTime criadaEm;
}

/// Tamanho máximo de cada termo de busca (`TAMANHO_MAXIMO_BUSCA` em
/// `backend/src/adapters/inbound/http/v1/ocorrencias_router.py`).
const tamanhoMaximoBusca = 200;

/// Busca livre sobre a listagem: os mesmos filtros do `FiltrosOcorrencias.tsx` do web.
/// Termos vazios viram `null` e não são enviados.
final class BuscaOcorrencias {
  const BuscaOcorrencias({this.texto, this.protocolo, this.natureza, this.de, this.ate});

  /// Apara os termos e descarta os vazios. [de] e [ate] já chegam como instantes
  /// (início e fim do dia escolhido, no fuso do aparelho).
  factory BuscaOcorrencias.de({
    String? texto,
    String? protocolo,
    String? natureza,
    DateTime? de,
    DateTime? ate,
  }) => BuscaOcorrencias(
    texto: _termo(texto),
    protocolo: _termo(protocolo),
    natureza: _termo(natureza),
    de: de,
    ate: ate,
  );

  /// Procura na descrição e no local.
  final String? texto;
  final String? protocolo;
  final String? natureza;

  /// Período da data do fato.
  final DateTime? de;
  final DateTime? ate;

  bool get vazia =>
      texto == null && protocolo == null && natureza == null && de == null && ate == null;

  /// Filtros da folha "Filtros" (tudo menos o texto do campo de busca).
  int get filtrosAvancados => [protocolo, natureza, de ?? ate].nonNulls.length;

  static String? _termo(String? valor) {
    final aparado = valor?.trim() ?? '';
    return aparado.isEmpty ? null : aparado;
  }

  @override
  bool operator ==(Object other) =>
      other is BuscaOcorrencias &&
      other.texto == texto &&
      other.protocolo == protocolo &&
      other.natureza == natureza &&
      other.de == de &&
      other.ate == ate;

  @override
  int get hashCode => Object.hash(texto, protocolo, natureza, de, ate);
}

/// Critérios de `GET /v1/ocorrencias` usados pelo app (o Agente só recebe as próprias).
final class FiltroOcorrencias {
  const FiltroOcorrencias({
    this.status = const {},
    this.somenteMinhas = false,
    this.maisRecentesPrimeiro = false,
    this.ordenarPorPrioridade = false,
    this.busca = const BuscaOcorrencias(),
  });

  final Set<StatusOcorrencia> status;
  final bool somenteMinhas;
  final bool maisRecentesPrimeiro;
  final bool ordenarPorPrioridade;
  final BuscaOcorrencias busca;

  FiltroOcorrencias comBusca(BuscaOcorrencias busca) => FiltroOcorrencias(
    status: status,
    somenteMinhas: somenteMinhas,
    maisRecentesPrimeiro: maisRecentesPrimeiro,
    ordenarPorPrioridade: ordenarPorPrioridade,
    busca: busca,
  );

  /// Igualdade por valor: o filtro é a chave das listas em cache no app.
  @override
  bool operator ==(Object other) =>
      other is FiltroOcorrencias &&
      other.somenteMinhas == somenteMinhas &&
      other.maisRecentesPrimeiro == maisRecentesPrimeiro &&
      other.ordenarPorPrioridade == ordenarPorPrioridade &&
      other.busca == busca &&
      other.status.length == status.length &&
      other.status.containsAll(status);

  @override
  int get hashCode => Object.hash(
    somenteMinhas,
    maisRecentesPrimeiro,
    ordenarPorPrioridade,
    busca,
    Object.hashAllUnordered(status),
  );
}

/// Evento publicado via WebSocket quando uma nova ocorrência entra na fila de revisão.
const eventoOcorrenciaCriada = 'OcorrenciaCriada';

const _pesoPrioridade = {
  PrioridadeOcorrencia.urgente: 4,
  PrioridadeOcorrencia.alta: 3,
  PrioridadeOcorrencia.media: 2,
  PrioridadeOcorrencia.baixa: 1,
};

/// Insere uma nova ocorrência na fila preservando a ordem do backend: mais graves
/// primeiro e, na mesma gravidade, mais antigas primeiro (`frontend/src/utils/filaDelegado.ts`).
List<OcorrenciaResumo> inserirOrdenadoNaFila(List<OcorrenciaResumo> itens, OcorrenciaResumo nova) {
  if (itens.any((item) => item.id == nova.id)) return itens;
  final lista = [...itens, nova];
  lista.sort((a, b) {
    final porPrioridade = (_pesoPrioridade[b.prioridade] ?? 0).compareTo(
      _pesoPrioridade[a.prioridade] ?? 0,
    );
    return porPrioridade != 0 ? porPrioridade : a.criadaEm.compareTo(b.criadaEm);
  });
  return lista;
}

/// Reconstrói um [OcorrenciaResumo] a partir do evento `OcorrenciaCriada` do WebSocket.
/// Retorna `null` se o payload não trouxer os campos mínimos para exibição.
OcorrenciaResumo? resumoDeEventoOcorrencia(
  Map<String, Object?> dados, {
  required DateTime ocorridoEm,
}) {
  final id = dados['ocorrencia_id'];
  final protocolo = dados['numero_protocolo'];
  final natureza = dados['natureza'];
  if (id is! String || id.isEmpty || protocolo is! String || natureza is! String) return null;
  final criadaRaw = dados['criada_em'];
  final criadaEm = criadaRaw is String ? (DateTime.tryParse(criadaRaw) ?? ocorridoEm) : ocorridoEm;
  final prioridadeRaw = dados['prioridade'];
  final prioridade = prioridadeRaw is String
      ? PrioridadeOcorrencia.values.where((p) => p.codigo == prioridadeRaw).firstOrNull ??
            PrioridadeOcorrencia.media
      : PrioridadeOcorrencia.media;
  final origemRaw = dados['origem'];
  final origem = origemRaw is String
      ? OrigemOcorrencia.values.where((o) => o.codigo == origemRaw).firstOrNull ??
            OrigemOcorrencia.policial
      : OrigemOcorrencia.policial;
  final lat = dados['latitude'];
  final lon = dados['longitude'];
  return OcorrenciaResumo(
    id: id,
    numeroProtocolo: protocolo,
    natureza: natureza,
    localizacao: dados['localizacao'] is String ? dados['localizacao']! as String : '',
    coordenada: Coordenada(
      latitude: lat is num ? lat.toDouble() : 0,
      longitude: lon is num ? lon.toDouble() : 0,
    ),
    status: StatusOcorrencia.aguardandoRevisao,
    prioridade: prioridade,
    dataHoraFato: criadaEm,
    criadaEm: criadaEm,
    atualizadaEm: criadaEm,
    agentePolicialId: dados['agente_policial_id'] is String
        ? dados['agente_policial_id']! as String
        : '',
    versao: 0,
    origem: origem,
  );
}
