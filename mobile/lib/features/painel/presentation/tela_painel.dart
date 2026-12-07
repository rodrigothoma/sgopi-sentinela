import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/cores_sgopi.dart';
import '../../../core/apresentacao/estado_erro.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../tempo_real/application/conexao_tempo_real.dart';
import '../../tempo_real/domain/tempo_real.dart';
import '../application/painel.dart';
import '../domain/viatura.dart';
import 'rotulos.dart';
import 'widgets/folha_viatura.dart';
import 'widgets/listas_painel.dart';
import 'widgets/mapa_painel.dart';

/// Zoom ao centralizar numa viatura: perto o bastante para ver a rua.
const _zoomViatura = 16.0;

/// UC02 na Central: mapa ao vivo das viaturas e das ocorrências a despachar,
/// espelhando o `PainelTaticoPage.tsx` do web.
class TelaPainel extends ConsumerStatefulWidget {
  const TelaPainel({super.key});

  @override
  ConsumerState<TelaPainel> createState() => _TelaPainelState();
}

class _TelaPainelState extends ConsumerState<TelaPainel> {
  final _mapa = MapController();
  var _modoLista = false;
  var _mapaFalhou = false;

  @override
  void dispose() {
    _mapa.dispose();
    super.dispose();
  }

  void _abrirOcorrencia(OcorrenciaResumo o) =>
      context.push(Rotas.despachoOcorrencia(o.id)).ignore();

  void _abrirViatura(Viatura v) => abrirFolhaViatura(
    context,
    v.id,
    aoCentralizar: _modoLista ? null : (c) => _mapa.move(pontoDe(c), _zoomViatura),
  ).ignore();

  /// RNF04: sem tiles, o painel continua útil com as listas.
  void _aoFalharTiles() {
    if (!mounted) return;
    setState(() {
      _mapaFalhou = true;
      _modoLista = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    ref.listen(painelProvider.select((e) => e.value?.ultimaChegada), (_, aviso) {
      if (aviso == null) return;
      context.avisar(t.chegadaAviso(aviso.prefixo, aviso.protocolo, aviso.numeroOrdem));
    });
    final estado = ref.watch(painelProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(t.painelTitulo),
        actions: [
          const _IndicadorConexao(),
          IconButton(
            key: const Key('painel.alternarModo'),
            tooltip: _modoLista ? t.painelVerMapa : t.painelVerLista,
            icon: Icon(_modoLista ? Icons.map_outlined : Icons.view_list_outlined),
            onPressed: () => setState(() => _modoLista = !_modoLista),
          ),
        ],
      ),
      body: switch (estado) {
        AsyncValue(:final value?) => _corpo(value),
        AsyncValue(:final error?) => EstadoErro(
          mensagem: mensagemErroPainel(t, error),
          aoTentarNovamente: () => ref.invalidate(painelProvider),
        ),
        _ => const ListaCarregando(quantidade: 4),
      },
    );
  }

  Widget _corpo(EstadoPainel estado) {
    final t = context.textos;
    final agora = ref.read(relogioProvider).agora();
    return DefaultTabController(
      length: 2,
      child: Column(
        children: [
          if (_modoLista && _mapaFalhou)
            MaterialBanner(
              key: const Key('painel.mapaIndisponivel'),
              content: Text(t.painelMapaIndisponivel),
              leading: Icon(Icons.map_outlined, color: context.cores.aviso),
              actions: const [SizedBox.shrink()],
            ),
          _Indicadores(estado),
          if (!_modoLista)
            Expanded(
              flex: 5,
              child: MapaPainel(
                estado: estado,
                controlador: _mapa,
                aoTocarOcorrencia: _abrirOcorrencia,
                aoTocarViatura: _abrirViatura,
                aoFalharTiles: _aoFalharTiles,
              ),
            ),
          TabBar(
            tabs: [
              Tab(text: t.painelAbaOcorrencias(estado.ocorrencias.length)),
              Tab(text: t.painelAbaViaturas(estado.viaturas.length)),
            ],
          ),
          Expanded(
            flex: 4,
            child: TabBarView(
              children: [
                ListaOcorrenciasPainel(ocorrencias: estado.ocorrencias, aoTocar: _abrirOcorrencia),
                ListaViaturasPainel(
                  viaturas: estado.viaturas,
                  agora: agora,
                  aoTocar: _abrirViatura,
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Ativas, em atendimento e sem sinal: os mesmos números do topo do painel web.
class _Indicadores extends StatelessWidget {
  const _Indicadores(this.estado);

  final EstadoPainel estado;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final c = context.cores;
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 4, 12, 8),
      child: Row(
        children: [
          _Indicador(
            chave: 'ativas',
            rotulo: t.kpiAtivas,
            valor: estado.ocorrencias.length,
            cor: c.perigo,
          ),
          _Indicador(
            chave: 'emAtendimento',
            rotulo: t.statusEmAtendimento,
            valor: estado.emAtendimento,
            cor: c.alta,
          ),
          _Indicador(
            chave: 'semSinal',
            rotulo: t.sinalSemSinal,
            valor: estado.semSinal.length,
            cor: c.aviso,
          ),
        ],
      ),
    );
  }
}

class _Indicador extends StatelessWidget {
  const _Indicador({
    required this.chave,
    required this.rotulo,
    required this.valor,
    required this.cor,
  });

  final String chave;
  final String rotulo;
  final int valor;
  final Color cor;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Expanded(
      child: Card(
        margin: const EdgeInsets.symmetric(horizontal: 4),
        color: CoresSgopi.fundoDe(cor),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 8),
          child: Column(
            children: [
              Text(
                '$valor',
                key: Key('painel.kpi.$chave'),
                style: tema.textTheme.headlineSmall?.copyWith(
                  color: cor,
                  fontWeight: FontWeight.w700,
                ),
              ),
              Text(
                rotulo,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: tema.textTheme.labelSmall,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _IndicadorConexao extends ConsumerWidget {
  const _IndicadorConexao();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final estado = ref.watch(estadoConexaoTempoRealProvider).value ?? EstadoConexao.conectando;
    final cor = corConexao(context.cores, estado);
    final rotulo = rotuloConexao(context.textos, estado);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 4),
      child: Tooltip(
        message: rotulo,
        child: Row(
          key: Key('painel.conexao.${estado.name}'),
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.circle, size: 10, color: cor),
            const SizedBox(width: 4),
            Text(rotulo, style: Theme.of(context).textTheme.labelMedium?.copyWith(color: cor)),
          ],
        ),
      ),
    );
  }
}
