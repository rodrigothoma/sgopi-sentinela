import 'package:flutter_test/flutter_test.dart';
import 'package:riverpod/riverpod.dart';
import 'package:sgopi_mobile/app/guarda_rotas.dart';
import 'package:sgopi_mobile/core/apresentacao/rotas.dart';
import 'package:sgopi_mobile/features/autenticacao/application/controlador_sessao.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import '../fakes/exemplos.dart';

AsyncValue<EstadoSessao> _logado(Papel papel) => AsyncData(ComSessao(sessaoDe(papel)));

void main() {
  test('enquanto restaura a sessão, fica na abertura', () {
    expect(redirecionar(const AsyncLoading(), Rotas.minhasOcorrencias), Rotas.abertura);
    expect(redirecionar(const AsyncLoading(), Rotas.abertura), isNull);
  });

  test('sem sessão, qualquer destino vai para o login', () {
    const semSessao = AsyncData<EstadoSessao>(SemSessao());
    expect(redirecionar(semSessao, Rotas.filaRevisao), Rotas.login);
    expect(redirecionar(semSessao, Rotas.login), isNull);
  });

  test('cada papel fica no próprio fluxo', () {
    expect(redirecionar(_logado(Papel.agente), Rotas.login), Rotas.minhasOcorrencias);
    expect(redirecionar(_logado(Papel.agente), Rotas.detalheOcorrencia('1')), isNull);
    expect(redirecionar(_logado(Papel.agente), Rotas.filaRevisao), Rotas.minhasOcorrencias);
    expect(redirecionar(_logado(Papel.delegado), Rotas.revisarOcorrencia('1')), isNull);
    expect(redirecionar(_logado(Papel.delegado), Rotas.registrarOcorrencia), Rotas.filaRevisao);
    expect(redirecionar(_logado(Papel.operadorCentral), Rotas.abertura), Rotas.painel);
    expect(redirecionar(_logado(Papel.operadorCentral), Rotas.despachoOcorrencia('1')), isNull);
    expect(redirecionar(_logado(Papel.supervisor), Rotas.minhasOcorrencias), Rotas.painel);
    expect(redirecionar(_logado(Papel.agente), Rotas.painel), Rotas.minhasOcorrencias);
    expect(redirecionar(_logado(Papel.delegado), Rotas.despachoOcorrencia('1')), isNull);
    expect(redirecionar(_logado(Papel.delegado), Rotas.abertura), Rotas.filaRevisao);
    expect(redirecionar(_logado(Papel.perito), Rotas.abertura), Rotas.semAcesso);
  });

  test('Agente, Delegado e Central têm o fluxo principal, Cartório, Notificações e Ajustes', () {
    expect(abasDoPapel(Papel.agente), [
      Aba.ocorrencias,
      Aba.cartorio,
      Aba.notificacoes,
      Aba.ajustes,
    ]);
    expect(abasDoPapel(Papel.delegado), [
      Aba.revisao,
      Aba.painel,
      Aba.cartorio,
      Aba.notificacoes,
      Aba.ajustes,
    ]);
    for (final papel in [Papel.operadorCentral, Papel.supervisor]) {
      expect(abasDoPapel(papel), [Aba.painel, Aba.cartorio, Aba.notificacoes, Aba.ajustes]);
    }
    expect(abasDoPapel(Papel.perito), isEmpty);
  });

  test('o Cartório sozinho não abre o app: o Escrivão continua no "use o web"', () {
    expect(abasDoPapel(Papel.escrivao), isEmpty);
    expect(redirecionar(_logado(Papel.escrivao), Rotas.cartorio), Rotas.semAcesso);
  });

  test('o Cartório e as suas telas ficam liberados para quem tem a aba', () {
    expect(redirecionar(_logado(Papel.agente), Rotas.medida('1')), isNull);
    expect(redirecionar(_logado(Papel.delegado), Rotas.novoInquerito), isNull);
    expect(redirecionar(_logado(Papel.delegado), Rotas.novaMedida), isNull);
    expect(redirecionar(_logado(Papel.operadorCentral), Rotas.inquerito('1')), isNull);
  });

  test('as abas comuns ficam liberadas para quem tem abas', () {
    for (final papel in [Papel.agente, Papel.delegado]) {
      expect(redirecionar(_logado(papel), Rotas.notificacoes), isNull);
      expect(redirecionar(_logado(papel), Rotas.ajustes), isNull);
    }
    expect(redirecionar(_logado(Papel.perito), Rotas.ajustes), Rotas.semAcesso);
    expect(redirecionar(_logado(Papel.perito), Rotas.semAcesso), isNull);
  });

  test('notificação abre a ocorrência no fluxo de cada papel', () {
    expect(Rotas.ocorrencia('7', podeRevisar: true), Rotas.revisarOcorrencia('7'));
    expect(Rotas.ocorrencia('7', podeRevisar: false), Rotas.detalheOcorrencia('7'));
    expect(
      Rotas.ocorrencia('7', podeRevisar: false, podeDespachar: true),
      Rotas.despachoOcorrencia('7'),
    );
  });

  test('aparelho configurado como terminal vai direto para /terminal sem sessão', () {
    const semSessao = AsyncData<EstadoSessao>(SemSessao());
    const config = AsyncData<ConfiguracaoTerminal?>(
      ConfiguracaoTerminal(
        viaturaId: 'vt-1',
        prefixo: 'VTR-01',
        placa: 'IXZ-1A23',
        credencial: 'cred',
      ),
    );
    expect(redirecionar(semSessao, Rotas.login, terminal: config), Rotas.terminal);
    expect(redirecionar(semSessao, Rotas.terminal, terminal: config), isNull);
    expect(redirecionar(semSessao, Rotas.login, terminal: const AsyncLoading()), Rotas.abertura);
  });
}
