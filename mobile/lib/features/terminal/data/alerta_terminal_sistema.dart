import 'package:flutter/services.dart';

import '../domain/portas.dart';

/// Alerta sonoro e tátil usando as APIs nativas do sistema (sem plugin adicional).
final class AlertaTerminalSistema implements PortaAlertaTerminal {
  const AlertaTerminalSistema();

  @override
  Future<void> alertarDespacho() async {
    await SystemSound.play(SystemSoundType.alert);
    await HapticFeedback.heavyImpact();
  }
}
