import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/contexto.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../autenticacao/domain/permissao.dart';
import '../../inqueritos/presentation/lista_inqueritos.dart';
import '../../medidas/presentation/lista_medidas.dart';

/// Aba "Cartório": inquéritos (RF06) e medidas protetivas (RF09), extras aprovados
/// pela equipe. Cada papel vê só a sub-aba que o backend deixa consultar; com uma
/// só, a lista aparece direto, sem a barra de sub-abas.
class TelaCartorio extends ConsumerWidget {
  const TelaCartorio({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = context.textos;
    final papel = ref.watch(sessaoAtualProvider)?.usuario.papel;
    final inqueritos = papel?.pode(Permissao.consultarInqueritos) ?? false;
    final medidas = papel?.pode(Permissao.consultarMedidas) ?? false;
    if (inqueritos && medidas) {
      return DefaultTabController(
        length: 2,
        child: Scaffold(
          appBar: AppBar(
            title: Text(t.cartorioTitulo),
            bottom: TabBar(
              tabs: [
                Tab(key: const Key('cartorio.inqueritos'), text: t.inqueritosTitulo),
                Tab(key: const Key('cartorio.medidas'), text: t.medidasTitulo),
              ],
            ),
          ),
          body: const TabBarView(children: [ListaInqueritos(), ListaMedidas()]),
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(title: Text(inqueritos ? t.inqueritosTitulo : t.medidasTitulo)),
      body: inqueritos ? const ListaInqueritos() : const ListaMedidas(),
    );
  }
}
