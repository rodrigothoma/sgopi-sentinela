import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/componentes/mapa_sgopi.dart';
import '../../../../core/apresentacao/contexto.dart';
import '../../../ocorrencias/domain/enums.dart';
import '../../../ocorrencias/domain/ocorrencia.dart';
import '../../application/painel.dart';
import '../../domain/viatura.dart';
import '../rotulos.dart';
import 'selos_viatura.dart';

LatLng pontoDe(Coordenada c) => LatLng(c.latitude, c.longitude);

/// Mapa tático: ocorrências, viaturas e a rota tracejada de quem está a caminho.
class MapaPainel extends StatelessWidget {
  const MapaPainel({
    required this.estado,
    required this.controlador,
    required this.aoTocarOcorrencia,
    required this.aoTocarViatura,
    required this.aoFalharTiles,
    super.key,
  });

  final EstadoPainel estado;
  final MapController controlador;
  final void Function(OcorrenciaResumo) aoTocarOcorrencia;
  final void Function(Viatura) aoTocarViatura;
  final VoidCallback aoFalharTiles;

  @override
  Widget build(BuildContext context) => MapaSgopi(
    key: const Key('painel.mapa'),
    controlador: controlador,
    aoFalharTiles: aoFalharTiles,
    camadas: [
      PolylineLayer(polylines: _rotas(context)),
      MarkerLayer(markers: _marcadoresOcorrencias(context)),
      MarkerLayer(markers: _marcadoresViaturas()),
    ],
  );

  /// Mesma regra do web: só viaturas em deslocamento mostram o trajeto até a ocorrência.
  List<Polyline> _rotas(BuildContext context) => [
    for (final v in estado.viaturas)
      if (v.situacao == SituacaoViatura.emDeslocamento && v.posicao != null)
        if (estado.ordemDaViatura(v.id) case final ordem?)
          if (estado.ocorrencia(ordem.ocorrenciaId) case final destino?)
            Polyline(
              points: [pontoDe(v.posicao!), pontoDe(destino.coordenada)],
              color: context.cores.informacao,
              strokeWidth: 3,
              pattern: StrokePattern.dashed(segments: const [8, 8]),
            ),
  ];

  /// As urgentes são desenhadas por último, ficando por cima das demais.
  List<Marker> _marcadoresOcorrencias(BuildContext context) {
    final ordenadas = [...estado.ocorrencias]
      ..sort((a, b) => b.prioridade.index.compareTo(a.prioridade.index));
    return [
      for (final o in ordenadas)
        Marker(
          point: pontoDe(o.coordenada),
          width: 40,
          height: 40,
          alignment: Alignment.topCenter,
          child: GestureDetector(
            key: Key('painel.marcador.ocorrencia.${o.id}'),
            onTap: () => aoTocarOcorrencia(o),
            child: Icon(
              o.prioridade == PrioridadeOcorrencia.urgente ? Icons.crisis_alert : Icons.location_on,
              size: 40,
              color: corOcorrenciaNoMapa(o.status, context.cores),
            ),
          ),
        ),
    ];
  }

  List<Marker> _marcadoresViaturas() => [
    for (final v in estado.viaturas)
      if (v.posicao case final posicao?)
        Marker(
          point: pontoDe(posicao),
          width: 96,
          height: 26,
          child: Center(
            child: GestureDetector(
              key: Key('painel.marcador.viatura.${v.id}'),
              onTap: () => aoTocarViatura(v),
              child: MarcadorViatura(v),
            ),
          ),
        ),
  ];
}
