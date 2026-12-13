import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/componentes/estado_vazio.dart';
import '../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../core/apresentacao/componentes/selo_cor.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/tipografia.dart';
import '../../../core/apresentacao/estado_erro.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../autenticacao/domain/permissao.dart';
import '../application/inqueritos.dart';
import '../domain/inquerito.dart';
import 'rotulos.dart';

/// Sub-aba "Inquéritos" do Cartório (RF06): a lista e, para o Delegado, "Instaurar".
class ListaInqueritos extends ConsumerStatefulWidget {
  const ListaInqueritos({super.key});

  @override
  ConsumerState<ListaInqueritos> createState() => _ListaInqueritosState();
}

class _ListaInqueritosState extends ConsumerState<ListaInqueritos> {
  var _filtro = FiltroInqueritos.emAndamento;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final podeGerir =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.gerirInqueritos) ?? false;
    Future<void> atualizar() => ref.refresh(listaInqueritosProvider.future);
    return Scaffold(
      body: Column(
        children: [
          _chips(context),
          Expanded(
            child: switch (ref.watch(listaInqueritosProvider)) {
              AsyncValue(:final value?) => RefreshIndicator(
                onRefresh: atualizar,
                child: _lista(context, value.where(_filtro.aceita).toList()),
              ),
              AsyncValue(:final error?) => EstadoErro(
                mensagem: mensagemErroInqueritos(t, error),
                aoTentarNovamente: atualizar,
              ),
              _ => const ListaCarregando(),
            },
          ),
        ],
      ),
      floatingActionButton: podeGerir
          ? FloatingActionButton.extended(
              key: const Key('inqueritos.instaurar'),
              heroTag: 'inqueritos.instaurar',
              onPressed: () => context.push(Rotas.novoInquerito),
              icon: const Icon(Icons.add),
              label: Text(t.instaurarInquerito),
            )
          : null,
    );
  }

  Widget _chips(BuildContext context) => SizedBox(
    height: 56,
    child: ListView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      children: [
        for (final filtro in FiltroInqueritos.values)
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ChoiceChip(
              key: Key('inqueritos.filtro.${filtro.name}'),
              label: Text(filtro.rotulo(context.textos)),
              selected: _filtro == filtro,
              onSelected: (_) => setState(() => _filtro = filtro),
            ),
          ),
      ],
    ),
  );

  Widget _lista(BuildContext context, List<Inquerito> itens) {
    if (itens.isEmpty) {
      return LayoutBuilder(
        builder: (context, limites) => SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: SizedBox(
            height: limites.maxHeight,
            child: EstadoVazio(
              icone: Icons.folder_open_outlined,
              titulo: context.textos.inqueritosVazio,
            ),
          ),
        ),
      );
    }
    return ListView.separated(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
      itemCount: itens.length,
      separatorBuilder: (_, _) => const SizedBox(height: 12),
      itemBuilder: (context, i) => _CartaoInquerito(itens[i]),
    );
  }
}

class _CartaoInquerito extends StatelessWidget {
  const _CartaoInquerito(this.inquerito);

  final Inquerito inquerito;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final tema = Theme.of(context);
    final i = inquerito;
    return Card(
      child: InkWell(
        key: Key('inqueritos.item.${i.id}'),
        onTap: () => context.push(Rotas.inquerito(i.id)),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Wrap(
                alignment: WrapAlignment.spaceBetween,
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 8,
                runSpacing: 4,
                children: [
                  Text(i.numero, style: estiloMono(context, base: tema.textTheme.titleSmall)),
                  SeloCor(texto: i.status.rotulo(t), cor: i.status.cor(context.cores)),
                ],
              ),
              const SizedBox(height: 6),
              Text(i.ementa, maxLines: 2, overflow: TextOverflow.ellipsis),
              const SizedBox(height: 6),
              Text(
                '${t.ocorrenciasVinculadas(i.ocorrencias.length)} · ${context.dataHora(i.dataAbertura)}',
                style: tema.textTheme.bodySmall?.copyWith(color: tema.colorScheme.onSurfaceVariant),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
