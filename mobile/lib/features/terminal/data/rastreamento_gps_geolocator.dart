import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';

import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/domain/portas.dart';
import '../domain/portas.dart';

/// Fluxo contínuo de GPS via `geolocator`, com notificação em primeiro plano no Android
/// para continuar enviando a posição mesmo com a tela apagada.
final class RastreamentoGpsGeolocator implements PortaRastreamentoGps {
  const RastreamentoGpsGeolocator();

  @override
  Stream<Coordenada> acompanhar({
    required String tituloNotificacao,
    required String textoNotificacao,
  }) async* {
    if (!await Geolocator.isLocationServiceEnabled()) {
      throw const LocalizacaoIndisponivel(MotivoLocalizacaoIndisponivel.servicoDesligado);
    }
    await _garantirPermissao();
    final configuracoes = _configuracoes(
      tituloNotificacao: tituloNotificacao,
      textoNotificacao: textoNotificacao,
    );
    await for (final posicao in Geolocator.getPositionStream(locationSettings: configuracoes)) {
      yield Coordenada(latitude: posicao.latitude, longitude: posicao.longitude);
    }
  }

  LocationSettings _configuracoes({
    required String tituloNotificacao,
    required String textoNotificacao,
  }) {
    if (defaultTargetPlatform == TargetPlatform.android) {
      return AndroidSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 0,
        intervalDuration: const Duration(seconds: 5),
        foregroundNotificationConfig: ForegroundNotificationConfig(
          notificationTitle: tituloNotificacao,
          notificationText: textoNotificacao,
          enableWakeLock: true,
        ),
      );
    }
    return const LocationSettings(accuracy: LocationAccuracy.high, distanceFilter: 0);
  }

  Future<void> _garantirPermissao() async {
    var permissao = await Geolocator.checkPermission();
    if (permissao == LocationPermission.denied) {
      permissao = await Geolocator.requestPermission();
    }
    if (permissao == LocationPermission.denied || permissao == LocationPermission.deniedForever) {
      throw const LocalizacaoIndisponivel(MotivoLocalizacaoIndisponivel.permissaoNegada);
    }
  }
}
