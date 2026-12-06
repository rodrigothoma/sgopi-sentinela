import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/componentes/estado_vazio.dart';
import '../../../../core/apresentacao/contexto.dart';
import '../../../../core/apresentacao/design/tipografia.dart';
import '../../../ocorrencias/domain/ocorrencia.dart';
import '../../../ocorrencias/presentation/widgets/cartao_ocorrencia.dart';
import '../../domain/viatura.dart';
import 'selos_viatura.dart';

class ListaOcorrenciasPainel extends StatelessWidget {
  const ListaOcorrenciasPainel({required this.ocorrencias, required this.aoTocar, super.key});

  final List<OcorrenciaResumo> ocorrencias;
  final void Function(OcorrenciaResumo) aoTocar;

  @override
  Widget build(BuildContext context) {
    if (ocorrencias.isEmpty) {
      return EstadoVazio(icone: Icons.task_alt, titulo: context.textos.painelSemOcorrencias);
    }
    return ListView.separated(
      key: const Key('painel.listaOcorrencias'),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      itemCount: ocorrencias.length,
      separatorBuilder: (_, _) => const SizedBox(height: 8),
      itemBuilder: (_, i) => CartaoOcorrencia(
        ocorrencias[i],
        key: Key('painel.ocorrencia.${ocorrencias[i].id}'),
        aoTocar: () => aoTocar(ocorrencias[i]),
      ),
    );
  }
}

/// Viaturas sem sinal vêm primeiro, com a hora da última posição: é a tabela que
/// substitui o mapa quando ele não carrega (RNF04).
class ListaViaturasPainel extends StatelessWidget {
  const ListaViaturasPainel({
    required this.viaturas,
    required this.agora,
    required this.aoTocar,
    super.key,
  });

  final List<Viatura> viaturas;
  final DateTime agora;
  final void Function(Viatura) aoTocar;

  @override
  Widget build(BuildContext context) {
    if (viaturas.isEmpty) {
      return EstadoVazio(
        icone: Icons.local_police_outlined,
        titulo: context.textos.painelSemViaturas,
      );
    }
    final ordenadas = [...viaturas]
      ..sort((a, b) {
        final porSinal = (b.sinal != SinalGps.ok ? 1 : 0) - (a.sinal != SinalGps.ok ? 1 : 0);
        return porSinal != 0 ? porSinal : a.prefixo.compareTo(b.prefixo);
      });
    return ListView.separated(
      key: const Key('painel.listaViaturas'),
      padding: const EdgeInsets.symmetric(vertical: 8),
      itemCount: ordenadas.length,
      separatorBuilder: (_, _) => const Divider(height: 1),
      itemBuilder: (_, i) => _ItemViatura(ordenadas[i], agora: agora, aoTocar: aoTocar),
    );
  }
}

class _ItemViatura extends StatelessWidget {
  const _ItemViatura(this.viatura, {required this.agora, required this.aoTocar});

  final Viatura viatura;
  final DateTime agora;
  final void Function(Viatura) aoTocar;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final v = viatura;
    final registradaEm = v.posicaoRegistradaEm;
    return ListTile(
      key: Key('painel.viatura.${v.id}'),
      onTap: () => aoTocar(v),
      leading: Icon(Icons.local_police, color: tema.colorScheme.onSurfaceVariant),
      title: Text(v.prefixo, style: estiloMono(context, base: tema.textTheme.titleSmall)),
      subtitle: Padding(
        padding: const EdgeInsets.only(top: 4),
        child: Wrap(
          spacing: 8,
          runSpacing: 4,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SeloSituacaoViatura(v.situacao),
            SeloSinal(v.sinal),
            Text(
              registradaEm == null
                  ? context.textos.sinalSemPosicao
                  : context.tempoRelativo(registradaEm, agora),
              style: tema.textTheme.bodySmall?.copyWith(color: tema.colorScheme.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }
}
