import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/contexto.dart';
import '../../domain/medida.dart';
import '../rotulos.dart';

/// Prorrogação sugerida ao abrir o diálogo; o Delegado pode trocar.
const _diasSugeridos = 90;

/// Pede os dias adicionais e a justificativa; `null` se cancelado.
Future<({int dias, String justificativa})?> pedirRenovacao(BuildContext context) =>
    showDialog(context: context, builder: (_) => const _DialogoRenovar());

class _DialogoRenovar extends StatefulWidget {
  const _DialogoRenovar();

  @override
  State<_DialogoRenovar> createState() => _DialogoRenovarState();
}

class _DialogoRenovarState extends State<_DialogoRenovar> {
  final _dias = TextEditingController(text: '$_diasSugeridos');
  final _justificativa = TextEditingController();
  String? _erroDias;
  String? _erroJustificativa;

  @override
  void dispose() {
    _dias.dispose();
    _justificativa.dispose();
    super.dispose();
  }

  void _enviar() {
    final t = context.textos;
    final dias = int.tryParse(_dias.text.trim());
    final diasValidos = dias != null && dias >= 1 && dias <= prorrogacaoMaximaDias;
    final erroTexto = validarTextoMedida(_justificativa.text);
    setState(() {
      _erroDias = diasValidos ? null : t.erroDiasAdicionais(prorrogacaoMaximaDias);
      _erroJustificativa = erroTexto == null ? null : mensagemErroMedida(t, erroTexto);
    });
    if (!diasValidos || erroTexto != null) return;
    Navigator.of(context).pop((dias: dias, justificativa: _justificativa.text));
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return AlertDialog(
      title: Text(t.renovarMedida),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            key: const Key('renovar.dias'),
            controller: _dias,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(labelText: t.campoDiasAdicionais, errorText: _erroDias),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const Key('renovar.justificativa'),
            controller: _justificativa,
            minLines: 3,
            maxLines: 6,
            maxLength: tamanhoMaximoTextoMedida,
            decoration: InputDecoration(
              labelText: t.campoJustificativa,
              errorText: _erroJustificativa,
            ),
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(t.cancelar)),
        FilledButton(
          key: const Key('renovar.confirmar'),
          onPressed: _enviar,
          child: Text(t.renovar),
        ),
      ],
    );
  }
}
