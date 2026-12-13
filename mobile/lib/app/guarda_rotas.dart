import 'package:riverpod/riverpod.dart';

import '../core/apresentacao/rotas.dart';
import '../features/autenticacao/application/controlador_sessao.dart';
import '../features/autenticacao/domain/papel.dart';
import '../features/autenticacao/domain/permissao.dart';
import '../features/terminal/domain/terminal.dart';

/// Abas da barra inferior, na ordem dos ramos do `StatefulShellRoute` em `roteador.dart`.
enum Aba {
  ocorrencias(Rotas.minhasOcorrencias),
  revisao(Rotas.filaRevisao),
  painel(Rotas.painel),
  cartorio(Rotas.cartorio),
  notificacoes(Rotas.notificacoes),
  ajustes(Rotas.ajustes);

  const Aba(this.caminho);

  final String caminho;
}

/// Abas visíveis para o papel: o fluxo principal (RF01, RF04 ou RF02), o Cartório
/// (inquéritos e medidas, extras aprovados) e as comuns. O Cartório sozinho não
/// basta: papéis sem fluxo principal no app (ex.: Escrivão) veem "use o sistema web".
List<Aba> abasDoPapel(Papel papel) {
  final principais = [
    if (papel.pode(Permissao.registrarOcorrencia)) Aba.ocorrencias,
    if (papel.pode(Permissao.revisarOcorrencia)) Aba.revisao,
    if (papel.pode(Permissao.acompanharAtendimento)) Aba.painel,
  ];
  if (principais.isEmpty) return const [];
  return [
    ...principais,
    if (papel.pode(Permissao.consultarInqueritos) || papel.pode(Permissao.consultarMedidas))
      Aba.cartorio,
    Aba.notificacoes,
    Aba.ajustes,
  ];
}

/// Tela inicial de cada papel: Agente (RF01), Delegado (RF04) e Central (RF02).
String inicioDoPapel(Papel papel) => abasDoPapel(papel).firstOrNull?.caminho ?? Rotas.semAcesso;

/// Decide para onde ir a cada navegação ou mudança de sessão (`null` = seguir).
///
/// Esconder telas não é segurança: o backend recusa com 403 o que o papel não pode.
/// A guarda só evita que o usuário caia num fluxo que não é o dele. Quando o aparelho
/// está configurado como terminal de viatura, ele vai direto para `/terminal` sem login.
String? redirecionar(
  AsyncValue<EstadoSessao> estado,
  String destino, {
  AsyncValue<ConfiguracaoTerminal?> terminal = const AsyncData(null),
}) {
  if (terminal.isLoading) return destino == Rotas.abertura ? null : Rotas.abertura;
  if (terminal.value != null) return destino == Rotas.terminal ? null : Rotas.terminal;
  final sessao = estado.value;
  if (sessao == null) return destino == Rotas.abertura ? null : Rotas.abertura;
  return switch (sessao) {
    SemSessao() => destino == Rotas.login ? null : Rotas.login,
    ComSessao(:final sessao) => _destinoPermitido(sessao.usuario.papel, destino),
  };
}

String? _destinoPermitido(Papel papel, String destino) {
  bool dentroDe(String caminho) => destino == caminho || destino.startsWith('$caminho/');
  final abas = abasDoPapel(papel);
  if (abas.isEmpty) return destino == Rotas.semAcesso ? null : Rotas.semAcesso;
  return abas.any((aba) => dentroDe(aba.caminho)) ? null : abas.first.caminho;
}
