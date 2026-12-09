import '../../../core/dominio/enum_api.dart';

/// Categorias de item apreendido (`backend/src/adapters/inbound/http/v1/apreensoes_router.py`).
enum TipoItemApreendido implements EnumApi {
  armaDeFogo('ARMA_DE_FOGO'),
  armaBranca('ARMA_BRANCA'),
  entorpecente('ENTORPECENTE'),
  veiculo('VEICULO'),
  valor('VALOR'),
  objeto('OBJETO');

  const TipoItemApreendido(this.codigo);

  @override
  final String codigo;

  static TipoItemApreendido deCodigo(String codigo) => enumDeCodigo(values, codigo);
}

enum UnidadeItemApreendido implements EnumApi {
  unidade('UNIDADE'),
  grama('GRAMA'),
  quilograma('QUILOGRAMA'),
  mililitro('MILILITRO'),
  litro('LITRO');

  const UnidadeItemApreendido(this.codigo);

  @override
  final String codigo;

  static UnidadeItemApreendido deCodigo(String codigo) => enumDeCodigo(values, codigo);
}

enum EstadoConservacaoItem implements EnumApi {
  novo('NOVO'),
  bom('BOM'),
  regular('REGULAR'),
  danificado('DANIFICADO'),
  inservivel('INSERVIVEL');

  const EstadoConservacaoItem(this.codigo);

  @override
  final String codigo;

  static EstadoConservacaoItem deCodigo(String codigo) => enumDeCodigo(values, codigo);
}

/// Transferência na cadeia de custódia de um item apreendido (somente leitura no app).
final class MovimentacaoCustodia {
  const MovimentacaoCustodia({
    required this.em,
    required this.porId,
    required this.destino,
    this.origem,
    this.observacao,
  });

  final DateTime em;
  final String porId;
  final String? origem;
  final String destino;
  final String? observacao;
}

/// Item vinculado ao inventário de apreensões da ocorrência (UC04, passo 4 — somente leitura).
final class ItemApreendido {
  const ItemApreendido({
    required this.id,
    required this.tipo,
    required this.descricao,
    required this.quantidade,
    required this.unidade,
    required this.estadoConservacao,
    required this.numeroLacre,
    required this.localizacaoDeposito,
    required this.localizacaoAtual,
    required this.registradoEm,
    required this.movimentacoes,
    this.numeroSerie,
    this.marca,
    this.calibre,
  });

  final String id;
  final TipoItemApreendido tipo;
  final String descricao;
  final int quantidade;
  final UnidadeItemApreendido unidade;
  final EstadoConservacaoItem estadoConservacao;
  final String numeroLacre;
  final String? numeroSerie;
  final String? marca;
  final String? calibre;
  final String localizacaoDeposito;
  final String localizacaoAtual;
  final DateTime registradoEm;
  final List<MovimentacaoCustodia> movimentacoes;
}
