import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/contexto.dart';
import '../../../../core/apresentacao/design/tipografia.dart';
import '../../application/dependencias.dart';
import '../../domain/despacho.dart';
import '../../domain/viatura.dart';
import '../rotulos.dart';
import 'selos_viatura.dart';

/// Viaturas que o backend sugere (as mais próximas com sinal) e, se nenhuma serve,
/// as disponíveis sem posição para despacho manual.
class SecaoSugestoes extends ConsumerWidget {
  const SecaoSugestoes({
    required this.ocorrenciaId,
    required this.enviando,
    required this.aoDespachar,
    super.key,
  });

  final String ocorrenciaId;
  final bool enviando;
  final void Function(Viatura) aoDespachar;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = sugestoesProvider(ocorrenciaId);
    final t = context.textos;
    return switch (ref.watch(provider)) {
      AsyncValue(:final value?) => _lista(context, value),
      AsyncValue(:final error?) => ListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(mensagemErroPainel(t, error)),
        trailing: IconButton(
          tooltip: t.tentarNovamente,
          icon: const Icon(Icons.refresh),
          onPressed: () => ref.invalidate(provider),
        ),
      ),
      _ => const Padding(
        padding: EdgeInsets.symmetric(vertical: 12),
        child: LinearProgressIndicator(),
      ),
    };
  }

  Widget _lista(BuildContext context, SugestoesDespacho s) {
    final t = context.textos;
    if (s.sugestoes.isNotEmpty) {
      return Column(
        children: [
          for (final (i, sugestao) in s.sugestoes.indexed)
            _ItemSugestao(
              viatura: sugestao.viatura,
              titulo: '#${i + 1} ${sugestao.viatura.prefixo}',
              detalhe: distanciaKm(t, sugestao.distanciaKm),
              habilitado: !enviando,
              aoDespachar: aoDespachar,
            ),
        ],
      );
    }
    final semPosicao = s.disponiveisSemPosicao;
    if (semPosicao.isEmpty) return Text(t.semViaturasDisponiveis);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          t.semElegiveisAviso,
          key: const Key('despacho.semElegiveis'),
          style: TextStyle(color: context.cores.aviso),
        ),
        for (final v in semPosicao)
          _ItemSugestao(
            viatura: v,
            titulo: v.prefixo,
            detalhe: null,
            habilitado: !enviando,
            aoDespachar: aoDespachar,
          ),
      ],
    );
  }
}

class _ItemSugestao extends StatelessWidget {
  const _ItemSugestao({
    required this.viatura,
    required this.titulo,
    required this.detalhe,
    required this.habilitado,
    required this.aoDespachar,
  });

  final Viatura viatura;
  final String titulo;
  final String? detalhe;
  final bool habilitado;
  final void Function(Viatura) aoDespachar;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final detalhe = this.detalhe;
    return ListTile(
      key: Key('despacho.sugestao.${viatura.id}'),
      contentPadding: EdgeInsets.zero,
      title: Text(titulo, style: estiloMono(context, base: tema.textTheme.titleSmall)),
      subtitle: Wrap(
        spacing: 8,
        runSpacing: 4,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [if (detalhe != null) Text(detalhe), SeloSinal(viatura.sinal)],
      ),
      trailing: FilledButton(
        key: Key('despacho.despachar.${viatura.id}'),
        onPressed: habilitado ? () => aoDespachar(viatura) : null,
        child: Text(context.textos.acaoDespachar),
      ),
    );
  }
}
