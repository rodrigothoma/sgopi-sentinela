import 'dart:io';

import 'package:file_picker/file_picker.dart';

import '../domain/arquivo_evidencia.dart';
import '../domain/portas.dart';

/// Adaptador de seleção de documentos PDF via `file_picker`.
final class SeletorDocumentoFilePicker implements PortaSeletorDocumento {
  const SeletorDocumentoFilePicker();

  @override
  Future<ArquivoEvidencia?> selecionarPdf() async {
    final resultado = await FilePicker.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['pdf'],
    );
    final escolhido = resultado.firstOrNull;
    final caminho = escolhido?.path;
    if (escolhido == null || caminho == null) return null;
    final tamanhoBytes = await File(caminho).length();
    return ArquivoEvidencia(caminho: caminho, nome: escolhido.name, tamanhoBytes: tamanhoBytes);
  }
}
