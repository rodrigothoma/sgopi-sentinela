import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/componentes/linha_info.dart';
import '../../../core/apresentacao/componentes/mapa_sgopi.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/tipografia.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/rotulos.dart';
import '../../ocorrencias/presentation/widgets/selo_prioridade.dart';
import '../../painel/domain/viatura.dart';
import '../../painel/presentation/widgets/selos_viatura.dart';
import '../application/controlador_terminal.dart';
import '../domain/terminal.dart';

/// Tela do modo terminal embarcado da viatura (UC02 / G2).
///
/// Funciona sem login de usuário, usando apenas a credencial `X-Credencial-Dispositivo`
/// armazenada de forma segura no aparelho.
class TelaTerminal extends ConsumerWidget {
  const TelaTerminal({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = context.textos;
    final configuracao = ref.watch(configuracaoTerminalProvider).value;
    final estado = ref.watch(controladorTerminalProvider);

    ref.listen(controladorTerminalProvider.select((e) => e.contadorEventos), (_, _) {
      final evento = ref.read(controladorTerminalProvider).ultimoEvento;
      if (evento == null) return;
      final mensagem = switch (evento) {
        EventoSituacaoTerminal.despachada => t.terminalAvisoDespachada,
        EventoSituacaoTerminal.chegouAoLocal => t.terminalAvisoNoLocal,
        EventoSituacaoTerminal.atendimentoEncerrado => t.terminalAvisoEncerrado,
      };
      context.avisar(mensagem);
    });

    if (configuracao == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(t.terminalTitulo),
        actions: [
          IconButton(
            key: const Key('terminal.desvincular'),
            tooltip: t.terminalDesvincular,
            icon: const Icon(Icons.link_off),
            onPressed: () => _confirmarDesvinculo(context, ref, configuracao.prefixo),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          _CartaoViatura(configuracao: configuracao, estado: estado),
          if (estado.erroRelogio) ...[
            const SizedBox(height: 12),
            _BannerAlerta(
              chave: const Key('terminal.erroRelogio'),
              icone: Icons.schedule_outlined,
              cor: context.cores.perigo,
              titulo: t.terminalErroRelogioTitulo,
              mensagem: t.terminalErroRelogioMensagem,
            ),
          ],
          if (estado.erroCredencial) ...[
            const SizedBox(height: 12),
            _BannerAlerta(
              chave: const Key('terminal.erroCredencial'),
              icone: Icons.gpp_bad_outlined,
              cor: context.cores.perigo,
              titulo: t.terminalErroCredencialTitulo,
              mensagem: t.terminalErroCredencialMensagem,
            ),
          ],
          if (estado.erroLocalizacao case final motivo?) ...[
            const SizedBox(height: 12),
            _BannerAlerta(
              chave: const Key('terminal.erroLocalizacao'),
              icone: Icons.location_off_outlined,
              cor: context.cores.aviso,
              titulo: t.terminalErroGpsTitulo,
              mensagem: mensagemLocalizacao(t, motivo),
            ),
          ],
          if (estado.situacao == SituacaoViatura.operando) ...[
            const SizedBox(height: 12),
            _BannerAlerta(
              chave: const Key('terminal.noLocal'),
              icone: Icons.where_to_vote_outlined,
              cor: context.cores.sucesso,
              titulo: t.terminalNoLocalTitulo,
              mensagem: t.terminalNoLocalMensagem,
            ),
          ],
          if (estado.ordemAtiva case final ordem?) ...[
            const SizedBox(height: 12),
            _CartaoDestino(ordem: ordem, posicaoViatura: estado.ultimaPosicao),
          ],
          const SizedBox(height: 16),
          _BotaoTransmissao(enviando: estado.enviando),
        ],
      ),
    );
  }

  Future<void> _confirmarDesvinculo(BuildContext context, WidgetRef ref, String prefixo) async {
    final t = context.textos;
    final confirmado = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(t.terminalDesvincular),
        content: Text(t.terminalDesvincularConfirmacao(prefixo)),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(t.cancelar)),
          FilledButton(
            key: const Key('terminal.confirmarDesvincular'),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(t.confirmar),
          ),
        ],
      ),
    );
    if (confirmado ?? false) {
      await ref.read(configuracaoTerminalProvider.notifier).desativar();
    }
  }
}

class _CartaoViatura extends ConsumerWidget {
  const _CartaoViatura({required this.configuracao, required this.estado});

  final ConfiguracaoTerminal configuracao;
  final EstadoTerminal estado;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = context.textos;
    final tema = Theme.of(context);
    final ultimoEnvio = estado.ultimoEnvioEm;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 10,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  configuracao.prefixo,
                  key: const Key('terminal.prefixo'),
                  style: estiloMono(context, base: tema.textTheme.headlineSmall),
                ),
                if (estado.situacao case final situacao?) SeloSituacaoViatura(situacao),
                SeloSinal(estado.sinal),
              ],
            ),
            const SizedBox(height: 8),
            LinhaInfo(icone: Icons.pin_outlined, rotulo: t.rotuloPlaca, valor: configuracao.placa),
            LinhaInfo(
              icone: Icons.podcasts,
              rotulo: t.terminalStatusEnvio,
              valor: estado.enviando ? t.terminalTransmitindo : t.terminalParado,
            ),
            LinhaInfo(
              icone: Icons.schedule,
              rotulo: t.rotuloUltimaPosicao,
              valor: ultimoEnvio == null
                  ? t.sinalSemPosicao
                  : context.tempoRelativo(ultimoEnvio, ref.read(relogioProvider).agora()),
            ),
          ],
        ),
      ),
    );
  }
}

class _CartaoDestino extends StatelessWidget {
  const _CartaoDestino({required this.ordem, required this.posicaoViatura});

  final OrdemAtivaTerminal ordem;
  final Coordenada? posicaoViatura;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final destino = LatLng(ordem.coordenada.latitude, ordem.coordenada.longitude);
    final atual = posicaoViatura == null
        ? null
        : LatLng(posicaoViatura!.latitude, posicaoViatura!.longitude);
    return CartaoSecao(
      key: const Key('terminal.destino'),
      titulo: ordem.apoio ? t.terminalDestinoApoio : t.terminalDestinoTitulo,
      icone: Icons.navigation_outlined,
      filhos: [
        Wrap(
          spacing: 8,
          runSpacing: 4,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(
              '${ordem.numeroOrdem} · ${ordem.numeroProtocolo}',
              style: estiloMono(context, base: Theme.of(context).textTheme.labelLarge),
            ),
            SeloPrioridade(ordem.prioridade),
          ],
        ),
        const SizedBox(height: 8),
        LinhaInfo(icone: Icons.report_outlined, rotulo: t.campoNatureza, valor: ordem.natureza),
        LinhaInfo(icone: Icons.place_outlined, rotulo: t.rotuloLocal, valor: ordem.localizacao),
        if (ordem.observacoes case final obs?)
          LinhaInfo(icone: Icons.notes_outlined, rotulo: t.terminalObservacoes, valor: obs),
        const SizedBox(height: 10),
        SizedBox(
          height: 200,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(12),
            child: MapaSgopi(
              centroInicial: destino,
              zoomInicial: 15,
              camadas: [
                if (atual != null)
                  PolylineLayer(
                    polylines: [
                      Polyline(
                        points: [atual, destino],
                        strokeWidth: 3,
                        color: context.cores.informacao,
                      ),
                    ],
                  ),
                MarkerLayer(
                  markers: [
                    Marker(
                      point: destino,
                      width: 36,
                      height: 36,
                      child: Icon(Icons.location_on, color: context.cores.perigo, size: 34),
                    ),
                    if (atual != null)
                      Marker(
                        point: atual,
                        width: 32,
                        height: 32,
                        child: Icon(Icons.local_police, color: context.cores.informacao, size: 28),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _BotaoTransmissao extends ConsumerWidget {
  const _BotaoTransmissao({required this.enviando});

  final bool enviando;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = context.textos;
    if (enviando) {
      return OutlinedButton.icon(
        key: const Key('terminal.parar'),
        onPressed: () => ref.read(controladorTerminalProvider.notifier).pararEnvio(),
        icon: const Icon(Icons.stop_circle_outlined),
        label: Text(t.terminalPararEnvio),
      );
    }
    return FilledButton.icon(
      key: const Key('terminal.iniciar'),
      onPressed: () => ref
          .read(controladorTerminalProvider.notifier)
          .iniciarEnvio(
            tituloNotificacao: t.terminalNotificacaoTitulo,
            textoNotificacao: t.terminalNotificacaoTexto,
          ),
      icon: const Icon(Icons.play_arrow),
      label: Text(t.terminalIniciarEnvio),
    );
  }
}

class _BannerAlerta extends StatelessWidget {
  const _BannerAlerta({
    required this.chave,
    required this.icone,
    required this.cor,
    required this.titulo,
    required this.mensagem,
  });

  final Key chave;
  final IconData icone;
  final Color cor;
  final String titulo;
  final String mensagem;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    key: chave,
    decoration: BoxDecoration(
      color: cor.withValues(alpha: 0.12),
      borderRadius: BorderRadius.circular(14),
      border: Border.all(color: cor.withValues(alpha: 0.45)),
    ),
    child: Padding(
      padding: const EdgeInsets.all(14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icone, color: cor),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(titulo, style: Theme.of(context).textTheme.titleSmall?.copyWith(color: cor)),
                const SizedBox(height: 2),
                Text(mensagem),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}
