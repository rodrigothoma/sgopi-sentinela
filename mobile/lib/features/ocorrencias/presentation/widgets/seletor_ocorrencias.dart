import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/componentes/estado_vazio.dart';
import '../../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../../core/apresentacao/contexto.dart';
import '../../../../core/apresentacao/design/tipografia.dart';
import '../../../../core/apresentacao/estado_erro.dart';
import '../../application/lista_ocorrencias.dart';
import '../../domain/enums.dart';
import '../../domain/ocorrencia.dart';
import '../rotulos.dart';
import 'busca_ocorrencias.dart';
import 'selo_status.dart';

/// Distância do fim da lista a partir da qual a próxima página é pedida.
const _margemCarregamento = 300.0;

/// Folha para escolher ocorrências com busca: várias (ao montar um inquérito) ou
/// uma só (origem de uma medida protetiva). Devolve `null` se fechada sem escolher.
Future<List<OcorrenciaResumo>?> escolherOcorrencias(
  BuildContext context, {
  required String titulo,
  required bool multipla,
  Set<StatusOcorrencia> status = const {},
  Set<String> excluir = const {},
}) => showModalBottomSheet<List<OcorrenciaResumo>>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => FractionallySizedBox(
    heightFactor: 0.9,
    child: _FolhaSeletor(titulo: titulo, multipla: multipla, status: status, excluir: excluir),
  ),
);

class _FolhaSeletor extends ConsumerStatefulWidget {
  const _FolhaSeletor({
    required this.titulo,
    required this.multipla,
    required this.status,
    required this.excluir,
  });

  final String titulo;
  final bool multipla;
  final Set<StatusOcorrencia> status;
  final Set<String> excluir;

  @override
  ConsumerState<_FolhaSeletor> createState() => _FolhaSeletorState();
}

class _FolhaSeletorState extends ConsumerState<_FolhaSeletor> {
  var _busca = const BuscaOcorrencias();
  final _escolhidas = <String, OcorrenciaResumo>{};

  FiltroOcorrencias get _filtro =>
      FiltroOcorrencias(status: widget.status, maisRecentesPrimeiro: true, busca: _busca);

  void _alternar(OcorrenciaResumo ocorrencia) {
    if (!widget.multipla) return Navigator.of(context).pop([ocorrencia]);
    setState(() {
      if (_escolhidas.remove(ocorrencia.id) == null) _escolhidas[ocorrencia.id] = ocorrencia;
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return SafeArea(
      child: Column(
        key: const Key('seletorOcorrencias'),
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Text(widget.titulo, style: Theme.of(context).textTheme.titleMedium),
          ),
          BarraBuscaOcorrencias(busca: _busca, aoMudar: (b) => setState(() => _busca = b)),
          Expanded(child: _lista(context)),
          if (widget.multipla)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
              child: SizedBox(
                width: double.infinity,
                child: FilledButton(
                  key: const Key('seletorOcorrencias.confirmar'),
                  onPressed: _escolhidas.isEmpty
                      ? null
                      : () => Navigator.of(context).pop(_escolhidas.values.toList()),
                  child: Text(t.adicionarOcorrencias(_escolhidas.length)),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _lista(BuildContext context) {
    final provider = listaOcorrenciasProvider(_filtro);
    return switch (ref.watch(provider)) {
      AsyncValue(:final value?) => _itens(context, value),
      AsyncValue(:final error?) => EstadoErro(
        mensagem: mensagemDeErro(context.textos, error),
        aoTentarNovamente: () => ref.invalidate(provider),
      ),
      _ => const ListaCarregando(quantidade: 3),
    };
  }

  Widget _itens(BuildContext context, EstadoListaOcorrencias estado) {
    final itens = estado.itens.where((o) => !widget.excluir.contains(o.id)).toList();
    if (itens.isEmpty) {
      return EstadoVazio(icone: Icons.search_off, titulo: context.textos.buscaSemResultado);
    }
    return NotificationListener<ScrollNotification>(
      onNotification: (aviso) {
        if (aviso.metrics.extentAfter < _margemCarregamento) {
          ref.read(listaOcorrenciasProvider(_filtro).notifier).carregarMais();
        }
        return false;
      },
      child: ListView.builder(
        itemCount: itens.length,
        itemBuilder: (context, i) => _item(context, itens[i]),
      ),
    );
  }

  Widget _item(BuildContext context, OcorrenciaResumo o) {
    final subtitulo = Text(
      '${o.natureza} · ${o.localizacao}',
      maxLines: 2,
      overflow: TextOverflow.ellipsis,
    );
    final titulo = Wrap(
      spacing: 8,
      runSpacing: 4,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(o.numeroProtocolo, style: estiloMono(context)),
        SeloStatus(o.status),
      ],
    );
    final chave = Key('seletorOcorrencias.${o.id}');
    if (!widget.multipla) {
      return ListTile(key: chave, title: titulo, subtitle: subtitulo, onTap: () => _alternar(o));
    }
    return CheckboxListTile(
      key: chave,
      value: _escolhidas.containsKey(o.id),
      onChanged: (_) => _alternar(o),
      title: titulo,
      subtitle: subtitulo,
    );
  }
}
