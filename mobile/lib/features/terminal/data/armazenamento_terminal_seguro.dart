import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../../core/http/json.dart';
import '../domain/portas.dart';
import '../domain/terminal.dart';
import 'terminal_mapper.dart';

/// Persiste a credencial de dispositivo no Keystore do Android, fora de texto puro.
final class ArmazenamentoTerminalSeguro implements ArmazenamentoTerminal {
  ArmazenamentoTerminalSeguro(this._armazenamento);

  static const _chave = 'sgopi.terminal';

  final FlutterSecureStorage _armazenamento;

  @override
  Future<ConfiguracaoTerminal?> carregar() async {
    final conteudo = await _armazenamento.read(key: _chave);
    if (conteudo == null) return null;
    try {
      return TerminalMapper.configuracaoDeJson(jsonDecode(conteudo) as Json);
    } on Object {
      await limpar();
      return null;
    }
  }

  @override
  Future<void> salvar(ConfiguracaoTerminal configuracao) => _armazenamento.write(
    key: _chave,
    value: jsonEncode(TerminalMapper.configuracaoParaJson(configuracao)),
  );

  @override
  Future<void> limpar() => _armazenamento.delete(key: _chave);
}
