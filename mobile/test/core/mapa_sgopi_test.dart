import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:sgopi_mobile/app/tema.dart';
import 'package:sgopi_mobile/core/apresentacao/componentes/mapa_sgopi.dart';
import 'package:sgopi_mobile/core/l10n/gerado/textos.dart';

void main() {
  testWidgets('monta o mapa com as camadas da tela e a atribuição do OpenStreetMap', (
    tester,
  ) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [provedorTilesProvider.overrideWithValue(null)],
        child: MaterialApp(
          theme: temaClaro(),
          locale: const Locale('pt'),
          localizationsDelegates: const [Textos.delegate, ...GlobalMaterialLocalizations.delegates],
          supportedLocales: Textos.supportedLocales,
          home: const Scaffold(
            body: MapaSgopi(
              camadas: [
                MarkerLayer(
                  markers: [
                    Marker(
                      point: centroPadraoMapa,
                      child: Text('VTR-01', key: Key('marcador')),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.byKey(const Key('marcador')), findsOneWidget);
    expect(find.text('© Colaboradores do OpenStreetMap'), findsOneWidget);
    expect(find.byType(TileLayer), findsNothing);
  });
}
