import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/contexto.dart';
import '../../../../core/apresentacao/design/cores_sgopi.dart';
import '../../../../core/apresentacao/design/tipografia.dart';
import '../../domain/viatura.dart';
import '../rotulos.dart';

/// Pílula "● TEXTO" na cor dada, no mesmo desenho do `SeloStatus` das ocorrências.
class SeloCor extends StatelessWidget {
  const SeloCor({required this.texto, required this.cor, super.key});

  final String texto;
  final Color cor;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: CoresSgopi.fundoDe(cor),
      borderRadius: BorderRadius.circular(999),
    ),
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
      child: Text(
        '● ${texto.toUpperCase()}',
        style: TextStyle(
          fontFamily: Fontes.destaque,
          fontWeight: FontWeight.w700,
          fontSize: 13,
          letterSpacing: 0.4,
          color: cor,
        ),
      ),
    ),
  );
}

class SeloSituacaoViatura extends StatelessWidget {
  const SeloSituacaoViatura(this.situacao, {super.key});

  final SituacaoViatura situacao;

  @override
  Widget build(BuildContext context) =>
      SeloCor(texto: situacao.rotulo(context.textos), cor: situacao.cor(context.cores));
}

/// Só aparece quando há problema: viatura com sinal não precisa de selo.
class SeloSinal extends StatelessWidget {
  const SeloSinal(this.sinal, {super.key});

  final SinalGps sinal;

  @override
  Widget build(BuildContext context) => sinal == SinalGps.ok
      ? const SizedBox.shrink()
      : SeloCor(texto: sinal.rotulo(context.textos), cor: context.cores.aviso);
}

/// Marcador da viatura no mapa: o prefixo sobre a cor da situação.
class MarcadorViatura extends StatelessWidget {
  const MarcadorViatura(this.viatura, {super.key});

  final Viatura viatura;

  @override
  Widget build(BuildContext context) {
    final cor = viatura.cor(context.cores);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: cor,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Theme.of(context).colorScheme.surface, width: 2),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.local_police, size: 14, color: Theme.of(context).colorScheme.surface),
            const SizedBox(width: 3),
            Flexible(
              child: Text(
                viatura.prefixo,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: estiloMono(context, base: Theme.of(context).textTheme.labelSmall).copyWith(
                  color: Theme.of(context).colorScheme.surface,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
