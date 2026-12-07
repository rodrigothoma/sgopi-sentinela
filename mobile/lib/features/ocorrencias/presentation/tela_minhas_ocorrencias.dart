import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../../core/l10n/gerado/textos.dart';
import '../domain/enums.dart';
import '../domain/ocorrencia.dart';
import 'rotulos.dart';
import 'widgets/busca_ocorrencias.dart';
import 'widgets/lista_ocorrencias_paginada.dart';

/// Status que o Agente costuma acompanhar, na ordem do fluxo (UC01 → UC04).
const _filtrosAgente = [
  StatusOcorrencia.aguardandoRevisao,
  StatusOcorrencia.emCorrecao,
  StatusOcorrencia.validada,
  StatusOcorrencia.rejeitada,
];

/// Home do Agente: as próprias ocorrências, mais recentes primeiro.
class TelaMinhasOcorrencias extends StatefulWidget {
  const TelaMinhasOcorrencias({super.key});

  @override
  State<TelaMinhasOcorrencias> createState() => _TelaMinhasOcorrenciasState();
}

class _TelaMinhasOcorrenciasState extends State<TelaMinhasOcorrencias> {
  StatusOcorrencia? _status;
  var _busca = const BuscaOcorrencias();

  FiltroOcorrencias get _filtro => FiltroOcorrencias(
    status: {?_status},
    somenteMinhas: true,
    maisRecentesPrimeiro: true,
    busca: _busca,
  );

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return Scaffold(
      appBar: AppBar(
        title: Text(t.minhasTitulo),
        bottom: PreferredSize(preferredSize: const Size.fromHeight(56), child: _chips(context)),
      ),
      body: Column(
        children: [
          BarraBuscaOcorrencias(busca: _busca, aoMudar: (b) => setState(() => _busca = b)),
          Expanded(
            child: ListaOcorrenciasPaginada(
              filtro: _filtro,
              mensagemVazia: _busca.vazia ? t.listaVazia : t.buscaSemResultado,
              dicaVazia: _status == null && _busca.vazia ? t.listaVaziaDica : null,
              iconeVazio: _busca.vazia ? Icons.assignment_outlined : Icons.search_off,
              acaoVazia: _busca.vazia ? null : _limparBusca(t),
              aoTocar: (o) => context.push(Rotas.detalheOcorrencia(o.id)),
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        key: const Key('minhas.registrar'),
        onPressed: () => context.push(Rotas.registrarOcorrencia),
        icon: const Icon(Icons.add),
        label: Text(t.registrarTitulo),
      ),
    );
  }

  Widget _limparBusca(Textos t) => OutlinedButton.icon(
    key: const Key('busca.limparVazia'),
    onPressed: () => setState(() => _busca = const BuscaOcorrencias()),
    icon: const Icon(Icons.filter_alt_off),
    label: Text(t.limparFiltros),
  );

  Widget _chips(BuildContext context) => SizedBox(
    height: 56,
    child: ListView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      children: [
        for (final status in [null, ..._filtrosAgente])
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ChoiceChip(
              label: Text(status?.rotulo(context.textos) ?? context.textos.filtroTodas),
              selected: _status == status,
              onSelected: (_) => setState(() => _status = status),
            ),
          ),
      ],
    ),
  );
}
