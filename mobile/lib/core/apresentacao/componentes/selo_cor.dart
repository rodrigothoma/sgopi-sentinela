import 'package:material_ui/material_ui.dart';

import '../design/cores_sgopi.dart';
import '../design/tipografia.dart';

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
