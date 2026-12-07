import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../contexto.dart';

/// Mesmo ponto inicial do painel web (`frontend/src/components/painel/leaflet.ts`):
/// Alegrete/RS, onde ficam as viaturas de demonstração.
const centroPadraoMapa = LatLng(-29.7833, -55.7919);
const zoomPadraoMapa = 13.0;

/// Tiles do OpenStreetMap, como o Leaflet do web. A política de uso do OSM exige
/// identificar o app (`userAgentPackageName`) e exibir a atribuição.
const _urlTiles = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const _pacoteApp = 'br.edu.unipampa.sgopi_mobile';

/// Falhas de tile que fazem o mapa ser considerado indisponível (mesma regra do web);
/// a tela então troca para a listagem tabular (RNF04).
const falhasParaMapaIndisponivel = 4;

/// Fonte dos tiles. Nos testes vira `null`: o mapa é montado sem baixar nada da rede.
final provedorTilesProvider = Provider<TileProvider?>((ref) => NetworkTileProvider());

/// Mapa base do app, sobre o qual cada tela coloca suas camadas (marcadores, rotas).
class MapaSgopi extends ConsumerStatefulWidget {
  const MapaSgopi({
    super.key,
    this.camadas = const [],
    this.controlador,
    this.centroInicial = centroPadraoMapa,
    this.zoomInicial = zoomPadraoMapa,
    this.aoTocar,
    this.aoFalharTiles,
  });

  final List<Widget> camadas;
  final MapController? controlador;
  final LatLng centroInicial;
  final double zoomInicial;
  final void Function(LatLng ponto)? aoTocar;

  /// Chamado uma vez, quando os tiles falham [falhasParaMapaIndisponivel] vezes.
  final VoidCallback? aoFalharTiles;

  @override
  ConsumerState<MapaSgopi> createState() => _MapaSgopiState();
}

class _MapaSgopiState extends ConsumerState<MapaSgopi> {
  var _falhas = 0;

  void _aoFalharTile(TileImage _, Object _, StackTrace? _) {
    _falhas++;
    if (_falhas == falhasParaMapaIndisponivel) widget.aoFalharTiles?.call();
  }

  @override
  Widget build(BuildContext context) {
    final provedor = ref.watch(provedorTilesProvider);
    final aoTocar = widget.aoTocar;
    return FlutterMap(
      mapController: widget.controlador,
      options: MapOptions(
        initialCenter: widget.centroInicial,
        initialZoom: widget.zoomInicial,
        backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest,
        interactionOptions: const InteractionOptions(
          flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
        ),
        onTap: aoTocar == null ? null : (_, ponto) => aoTocar(ponto),
      ),
      children: [
        if (provedor != null)
          TileLayer(
            urlTemplate: _urlTiles,
            userAgentPackageName: _pacoteApp,
            tileProvider: provedor,
            errorTileCallback: _aoFalharTile,
          ),
        ...widget.camadas,
        SimpleAttributionLayer(builder: (context) => Text('© ${context.textos.mapaAtribuicao}')),
      ],
    );
  }
}
