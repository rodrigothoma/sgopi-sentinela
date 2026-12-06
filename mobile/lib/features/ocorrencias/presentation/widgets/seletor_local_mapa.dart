import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/componentes/mapa_sgopi.dart';
import '../../../../core/apresentacao/contexto.dart';
import '../../domain/ocorrencia.dart';

/// Zoom ao abrir já com um ponto marcado: perto o bastante para acertar a rua.
const _zoomComPonto = 16.0;

/// Abre o mapa em tela cheia para marcar onde o fato aconteceu, quando não foi
/// onde o Agente está. Devolve `null` se ele cancelar.
Future<Coordenada?> escolherLocalNoMapa(BuildContext context, {Coordenada? inicial}) =>
    showDialog<Coordenada>(
      context: context,
      builder: (_) => Dialog.fullscreen(child: _SeletorLocalMapa(inicial)),
    );

class _SeletorLocalMapa extends StatefulWidget {
  const _SeletorLocalMapa(this.inicial);

  final Coordenada? inicial;

  @override
  State<_SeletorLocalMapa> createState() => _SeletorLocalMapaState();
}

class _SeletorLocalMapaState extends State<_SeletorLocalMapa> {
  late LatLng? _ponto = switch (widget.inicial) {
    final c? => LatLng(c.latitude, c.longitude),
    null => null,
  };

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final ponto = _ponto;
    return Scaffold(
      appBar: AppBar(
        leading: IconButton(
          tooltip: t.cancelar,
          icon: const Icon(Icons.close),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: Text(t.escolherLocalTitulo),
        actions: [
          TextButton(
            key: const Key('seletorLocal.usar'),
            onPressed: ponto == null
                ? null
                : () =>
                      Navigator.of(context)
                          .pop(Coordenada(latitude: ponto.latitude, longitude: ponto.longitude)),
            child: Text(t.usarEsteLocal),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Text(t.toqueNoMapaDica, textAlign: TextAlign.center),
          ),
          Expanded(
            child: MapaSgopi(
              key: const Key('seletorLocal.mapa'),
              centroInicial: ponto ?? centroPadraoMapa,
              zoomInicial: ponto == null ? zoomPadraoMapa : _zoomComPonto,
              aoTocar: (p) => setState(() => _ponto = p),
              camadas: [
                if (ponto != null)
                  MarkerLayer(
                    markers: [
                      Marker(
                        point: ponto,
                        width: 44,
                        height: 44,
                        alignment: Alignment.topCenter,
                        child: Icon(
                          Icons.location_on,
                          size: 44,
                          color: Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ],
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
