/// Configuração por ambiente, injetada na compilação:
/// `flutter run --dart-define=API_BASE_URL=http://192.168.0.10:8000`.
///
/// O padrão `10.0.2.2` é o endereço da máquina hospedeira visto do emulador Android.
abstract final class Ambiente {
  static const urlBaseApi = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  /// WebSocket de tempo real no mesmo servidor da API (`http`→`ws`, `https`→`wss`).
  static Uri get urlTempoReal => urlTempoRealDe(urlBaseApi);
}

/// Mesma regra de `frontend/src/services/tempoRealService.ts`: troca o esquema e
/// acrescenta `/v1/tempo-real` ao caminho da API.
Uri urlTempoRealDe(String urlBase) {
  final api = Uri.parse(urlBase);
  final caminho = api.path.endsWith('/') ? api.path.substring(0, api.path.length - 1) : api.path;
  return api.replace(scheme: api.scheme == 'https' ? 'wss' : 'ws', path: '$caminho/v1/tempo-real');
}
