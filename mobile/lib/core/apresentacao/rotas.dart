/// Caminhos de navegação do app (go_router), num só lugar para telas e roteador.
abstract final class Rotas {
  static const abertura = '/';
  static const login = '/login';
  static const semAcesso = '/sem-acesso';
  static const minhasOcorrencias = '/ocorrencias';
  static const registrarOcorrencia = '/ocorrencias/nova';
  static const filaRevisao = '/revisao';
  static const painel = '/painel';
  static const cartorio = '/cartorio';
  static const novoInquerito = '/cartorio/inqueritos/novo';
  static const novaMedida = '/cartorio/medidas/nova';
  static const notificacoes = '/notificacoes';
  static const ajustes = '/ajustes';
  static const terminal = '/terminal';

  static String detalheOcorrencia(String id) => '/ocorrencias/$id';
  static String corrigirOcorrencia(String id) => '/ocorrencias/$id/corrigir';
  static String revisarOcorrencia(String id) => '/revisao/$id';
  static String despachoOcorrencia(String id) => '/painel/$id';
  static String inquerito(String id) => '/cartorio/inqueritos/$id';
  static String medida(String id) => '/cartorio/medidas/$id';

  /// Onde abrir uma ocorrência citada fora da lista (ex.: notificação): o Delegado
  /// vai para a revisão, a Central para o despacho e o Agente para o detalhe.
  static String ocorrencia(String id, {required bool podeRevisar, bool podeDespachar = false}) =>
      podeRevisar
      ? revisarOcorrencia(id)
      : podeDespachar
      ? despachoOcorrencia(id)
      : detalheOcorrencia(id);
}
