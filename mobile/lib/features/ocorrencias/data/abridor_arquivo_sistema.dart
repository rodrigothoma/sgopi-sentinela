import 'dart:io';
import 'dart:typed_data';

import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../domain/portas.dart';

/// Grava o arquivo baixado em diretório temporário e o abre com o app padrão do sistema.
final class AbridorArquivoSistema implements PortaAbridorArquivo {
  const AbridorArquivoSistema();

  static final _caracteresInvalidos = RegExp(r'[^a-zA-Z0-9._-]');

  @override
  Future<void> abrir(
    Uint8List bytes, {
    required String nomeArquivo,
    required String tipoMime,
  }) async {
    final pasta = await getTemporaryDirectory();
    final nomeSeguro = nomeArquivo.replaceAll(_caracteresInvalidos, '_');
    final arquivo = File('${pasta.path}/$nomeSeguro');
    await arquivo.writeAsBytes(bytes, flush: true);
    final resultado = await OpenFilex.open(arquivo.path, type: tipoMime);
    if (resultado.type != ResultType.done) {
      throw const ArquivoNaoAberto();
    }
  }
}
