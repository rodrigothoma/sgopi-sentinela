import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../../core/l10n/gerado/textos.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/widgets/busca_ocorrencias.dart';
import '../../ocorrencias/presentation/widgets/lista_ocorrencias_paginada.dart';
import '../application/fila_revisao.dart';

/// Home do Delegado: 5 abas espelhando o web (`GRUPOS_FILA_DELEGADO`), com atualização
/// ao vivo na aba "Aguardando" e busca reaproveitada em cada aba.
class TelaFilaRevisao extends StatefulWidget {
  const TelaFilaRevisao({super.key});

  @override
  State<TelaFilaRevisao> createState() => _TelaFilaRevisaoState();
}

class _TelaFilaRevisaoState extends State<TelaFilaRevisao> {
  var _busca = const BuscaOcorrencias();

  String _rotuloAba(Textos t, AbaFilaRevisao aba) => switch (aba) {
    AbaFilaRevisao.aguardando => t.filaAbaAguardando,
    AbaFilaRevisao.emCorrecao => t.filaAbaEmCorrecao,
    AbaFilaRevisao.validadas => t.filaAbaValidadas,
    AbaFilaRevisao.encerradas => t.filaAbaEncerradas,
    AbaFilaRevisao.arquivadas => t.filaAbaArquivadas,
  };

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return DefaultTabController(
      length: AbaFilaRevisao.values.length,
      child: Scaffold(
        appBar: AppBar(
          title: Text(t.filaTitulo),
          bottom: TabBar(
            isScrollable: true,
            tabAlignment: TabAlignment.start,
            tabs: [
              for (final aba in AbaFilaRevisao.values)
                Tab(key: Key('fila.aba.${aba.name}'), text: _rotuloAba(t, aba)),
            ],
          ),
        ),
        body: Column(
          children: [
            BarraBuscaOcorrencias(busca: _busca, aoMudar: (b) => setState(() => _busca = b)),
            Expanded(
              child: TabBarView(
                children: [
                  for (final aba in AbaFilaRevisao.values)
                    ListaOcorrenciasPaginada(
                      filtro: aba.filtro.comBusca(_busca),
                      mensagemVazia: !_busca.vazia
                          ? t.buscaSemResultado
                          : aba == AbaFilaRevisao.aguardando
                          ? t.filaVazia
                          : t.listaVazia,
                      dicaVazia: _busca.vazia && aba == AbaFilaRevisao.aguardando
                          ? t.filaVaziaDica
                          : null,
                      iconeVazio: !_busca.vazia
                          ? Icons.search_off
                          : aba == AbaFilaRevisao.aguardando
                          ? Icons.task_alt
                          : Icons.inbox_outlined,
                      acaoVazia: _busca.vazia
                          ? null
                          : OutlinedButton.icon(
                              key: const Key('busca.limparVazia'),
                              onPressed: () => setState(() => _busca = const BuscaOcorrencias()),
                              icon: const Icon(Icons.filter_alt_off),
                              label: Text(t.limparFiltros),
                            ),
                      aoTocar: (o) => context.push(Rotas.revisarOcorrencia(o.id)),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
