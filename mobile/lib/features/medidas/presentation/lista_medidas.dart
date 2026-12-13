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
import '../application/medidas.dart';
import '../domain/medida.dart';
import 'rotulos.dart';

/// Sub-aba "Medidas protetivas" do Cartório (RF09): a lista e, para o Delegado, "Conceder".
class ListaMedidas extends ConsumerStatefulWidget {
  const ListaMedidas({super.key});

  @override
  ConsumerState<ListaMedidas> createState() => _ListaMedidasState();
}

class _ListaMedidasState extends ConsumerState<ListaMedidas> {
  var _filtro = FiltroMedidas.vigentes;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final podeGerir =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.gerirMedidas) ?? false;
    Future<void> atualizar() => ref.refresh(medidasProvider.future);
    return Scaffold(
      body: Column(
        children: [
          _chips(context),
          Expanded(
            child: switch (ref.watch(medidasProvider)) {
              AsyncValue(:final value?) => RefreshIndicator(
                onRefresh: atualizar,
                child: _lista(context, value.where(_filtro.aceita).toList()),
              ),
              AsyncValue(:final error?) => EstadoErro(
                mensagem: mensagemErroMedidas(t, error),
                aoTentarNovamente: atualizar,
              ),
              _ => const ListaCarregando(),
            },
          ),
        ],
      ),
      floatingActionButton: podeGerir
          ? FloatingActionButton.extended(
              key: const Key('medidas.conceder'),
              heroTag: 'medidas.conceder',
              onPressed: () => context.push(Rotas.novaMedida),
              icon: const Icon(Icons.add),
              label: Text(t.concederMedida),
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
        for (final filtro in FiltroMedidas.values)
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ChoiceChip(
              key: Key('medidas.filtro.${filtro.name}'),
              label: Text(filtro.rotulo(context.textos)),
              selected: _filtro == filtro,
              onSelected: (_) => setState(() => _filtro = filtro),
            ),
          ),
      ],
    ),
  );

  Widget _lista(BuildContext context, List<MedidaProtetiva> itens) {
    if (itens.isEmpty) {
      return LayoutBuilder(
        builder: (context, limites) => SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: SizedBox(
            height: limites.maxHeight,
            child: EstadoVazio(icone: Icons.shield_outlined, titulo: context.textos.medidasVazio),
          ),
        ),
      );
    }
    return ListView.separated(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
      itemCount: itens.length,
      separatorBuilder: (_, _) => const SizedBox(height: 12),
      itemBuilder: (context, i) => _CartaoMedida(itens[i]),
    );
  }
}

class _CartaoMedida extends StatelessWidget {
  const _CartaoMedida(this.medida);

  final MedidaProtetiva medida;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final tema = Theme.of(context);
    final m = medida;
    final secundario = tema.textTheme.bodySmall?.copyWith(
      color: m.venceEmBreve ? context.cores.perigo : tema.colorScheme.onSurfaceVariant,
      fontWeight: m.venceEmBreve ? FontWeight.w700 : null,
    );
    return Card(
      child: InkWell(
        key: Key('medidas.item.${m.id}'),
        onTap: () => context.push(Rotas.medida(m.id)),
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
                  Text(m.numero, style: estiloMono(context, base: tema.textTheme.titleSmall)),
                  SeloCor(texto: m.status.rotulo(t), cor: m.status.cor(context.cores)),
                ],
              ),
              const SizedBox(height: 6),
              Text(m.tipos.map((r) => r.rotulo(t)).join(' · ')),
              const SizedBox(height: 6),
              Text(
                m.status.vigente
                    ? t.venceEm(context.dia(m.dataVencimento), m.diasRestantes)
                    : t.vencimentoEm(context.dia(m.dataVencimento)),
                key: Key('medidas.vencimento.${m.id}'),
                style: secundario,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
