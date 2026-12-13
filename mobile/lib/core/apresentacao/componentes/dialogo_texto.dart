import 'package:material_ui/material_ui.dart';

import '../contexto.dart';

/// Diálogo com um campo de texto longo (relatório, motivo, justificativa).
/// Devolve o texto quando [validar] não acusa erro, ou `null` se cancelado.
Future<String?> pedirTexto(
  BuildContext context, {
  required String titulo,
  required String rotulo,
  required String acao,
  required String? Function(String texto) validar,
  String? aviso,
  int? tamanhoMaximo,
}) => showDialog<String>(
  context: context,
  builder: (_) => _DialogoTexto(
    titulo: titulo,
    rotulo: rotulo,
    acao: acao,
    validar: validar,
    aviso: aviso,
    tamanhoMaximo: tamanhoMaximo,
  ),
);

class _DialogoTexto extends StatefulWidget {
  const _DialogoTexto({
    required this.titulo,
    required this.rotulo,
    required this.acao,
    required this.validar,
    this.aviso,
    this.tamanhoMaximo,
  });

  final String titulo;
  final String rotulo;
  final String acao;
  final String? Function(String texto) validar;
  final String? aviso;
  final int? tamanhoMaximo;

  @override
  State<_DialogoTexto> createState() => _DialogoTextoState();
}

class _DialogoTextoState extends State<_DialogoTexto> {
  final _texto = TextEditingController();
  String? _erro;

  @override
  void dispose() {
    _texto.dispose();
    super.dispose();
  }

  void _enviar() {
    final erro = widget.validar(_texto.text);
    if (erro != null) return setState(() => _erro = erro);
    Navigator.of(context).pop(_texto.text);
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.titulo),
    scrollable: true,
    content: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (widget.aviso case final aviso?) ...[Text(aviso), const SizedBox(height: 12)],
        TextField(
          key: const Key('dialogo.texto'),
          controller: _texto,
          autofocus: true,
          minLines: 3,
          maxLines: 8,
          maxLength: widget.tamanhoMaximo,
          decoration: InputDecoration(labelText: widget.rotulo, errorText: _erro),
        ),
      ],
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.of(context).pop(),
        child: Text(context.textos.cancelar),
      ),
      FilledButton(
        key: const Key('dialogo.confirmar'),
        onPressed: _enviar,
        child: Text(widget.acao),
      ),
    ],
  );
}
