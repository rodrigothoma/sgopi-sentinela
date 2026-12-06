import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/widgets/busca_ocorrencias.dart';
import '../../ocorrencias/presentation/widgets/lista_ocorrencias_paginada.dart';
import '../application/fila_revisao.dart';

/// Home do Delegado: ocorrências aguardando revisão, as mais graves primeiro.
class TelaFilaRevisao extends StatefulWidget {
  const TelaFilaRevisao({super.key});

  @override
  State<TelaFilaRevisao> createState() => _TelaFilaRevisaoState();
}

class _TelaFilaRevisaoState extends State<TelaFilaRevisao> {
  var _busca = const BuscaOcorrencias();

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return Scaffold(
      appBar: AppBar(title: Text(t.filaTitulo)),
      body: Column(
        children: [
          BarraBuscaOcorrencias(busca: _busca, aoMudar: (b) => setState(() => _busca = b)),
          Expanded(
            child: ListaOcorrenciasPaginada(
              filtro: filtroFilaRevisao.comBusca(_busca),
              mensagemVazia: _busca.vazia ? t.filaVazia : t.buscaSemResultado,
              dicaVazia: _busca.vazia ? t.filaVaziaDica : null,
              iconeVazio: _busca.vazia ? Icons.task_alt : Icons.search_off,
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
          ),
        ],
      ),
    );
  }
}
