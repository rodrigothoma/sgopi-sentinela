import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../../core/aplicacao/dependencias.dart';
import '../../../../core/apresentacao/componentes/linha_info.dart';
import '../../../../core/apresentacao/contexto.dart';
import '../../../../core/apresentacao/design/tipografia.dart';
import '../../../autenticacao/application/controlador_sessao.dart';
import '../../../autenticacao/domain/permissao.dart';
import '../../../ocorrencias/domain/ocorrencia.dart';
import '../../../terminal/application/controlador_terminal.dart';
import '../../application/painel.dart';
import '../../domain/viatura.dart';
import '../rotulos.dart';
import 'selos_viatura.dart';

/// Detalhe da viatura tocada no mapa ou na lista. Acompanha o tempo real: a situação
/// e o sinal mudam com a folha aberta. [aoCentralizar] é `null` no modo lista.
Future<void> abrirFolhaViatura(
  BuildContext context,
  String viaturaId, {
  void Function(Coordenada)? aoCentralizar,
}) => showModalBottomSheet<void>(
  context: context,
  showDragHandle: true,
  isScrollControlled: true,
  builder: (_) => _FolhaViatura(viaturaId, aoCentralizar: aoCentralizar),
);

class _FolhaViatura extends ConsumerStatefulWidget {
  const _FolhaViatura(this.viaturaId, {this.aoCentralizar});

  final String viaturaId;
  final void Function(Coordenada)? aoCentralizar;

  @override
  ConsumerState<_FolhaViatura> createState() => _FolhaViaturaState();
}

class _FolhaViaturaState extends ConsumerState<_FolhaViatura> {
  bool _enviando = false;

  Future<void> _alternar(Viatura viatura) async {
    setState(() => _enviando = true);
    final t = context.textos;
    try {
      await ref.read(painelProvider.notifier).alterarDisponibilidade(viatura);
      if (mounted) {
        context.avisar(
          t.disponibilidadeAlterada(viatura.prefixo, viatura.situacao.alternada.rotulo(t)),
        );
      }
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroPainel(t, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  Future<void> _usarComoTerminal(Viatura viatura) async {
    final t = context.textos;
    final confirmado = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(t.terminalUsarEsteAparelho),
        content: Text(t.terminalAtivarConfirmacao(viatura.prefixo)),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(t.cancelar)),
          FilledButton(
            key: const Key('painel.confirmarTerminal'),
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(t.confirmar),
          ),
        ],
      ),
    );
    if (!(confirmado ?? false) || !mounted) return;
    setState(() => _enviando = true);
    try {
      await ref.read(configuracaoTerminalProvider.notifier).ativarPara(viatura);
      if (mounted) Navigator.of(context).pop();
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroPainel(t, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final viatura = ref.watch(painelProvider).value?.viatura(widget.viaturaId);
    if (viatura == null) return const SizedBox(height: 120);
    final t = context.textos;
    final tema = Theme.of(context);
    final podeGerir =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.gerirFrota) ?? false;
    final registradaEm = viatura.posicaoRegistradaEm;
    final posicao = viatura.posicao;
    final aoCentralizar = widget.aoCentralizar;
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
        child: Column(
          key: const Key('painel.folhaViatura'),
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 12,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(viatura.prefixo, style: estiloMono(context, base: tema.textTheme.titleLarge)),
                SeloSituacaoViatura(viatura.situacao),
                SeloSinal(viatura.sinal),
              ],
            ),
            const SizedBox(height: 8),
            LinhaInfo(icone: Icons.pin_outlined, rotulo: t.rotuloPlaca, valor: viatura.placa),
            if (viatura.responsavel case final responsavel?)
              LinhaInfo(
                icone: Icons.badge_outlined,
                rotulo: t.rotuloResponsavel,
                valor: responsavel,
              ),
            LinhaInfo(
              icone: Icons.gps_fixed,
              rotulo: t.rotuloSinal,
              valor: viatura.sinal.rotulo(t),
            ),
            LinhaInfo(
              icone: Icons.schedule,
              rotulo: t.rotuloUltimaPosicao,
              valor: registradaEm == null
                  ? t.sinalSemPosicao
                  : context.tempoRelativo(registradaEm, ref.read(relogioProvider).agora()),
            ),
            if (podeGerir && viatura.situacao.alternaDisponibilidade)
              SwitchListTile(
                key: const Key('painel.disponibilidade'),
                contentPadding: EdgeInsets.zero,
                title: Text(t.viaturaEmServico),
                subtitle: Text(t.viaturaEmServicoAjuda),
                value: viatura.situacao == SituacaoViatura.disponivel,
                onChanged: _enviando ? null : (_) => _alternar(viatura),
              ),
            if (aoCentralizar != null && posicao != null) ...[
              const SizedBox(height: 8),
              OutlinedButton.icon(
                key: const Key('painel.centralizar'),
                onPressed: () {
                  Navigator.of(context).pop();
                  aoCentralizar(posicao);
                },
                icon: const Icon(Icons.my_location),
                label: Text(t.acaoCentralizar),
              ),
            ],
            if (podeGerir) ...[
              const SizedBox(height: 8),
              OutlinedButton.icon(
                key: const Key('painel.usarComoTerminal'),
                onPressed: _enviando ? null : () => _usarComoTerminal(viatura),
                icon: const Icon(Icons.smartphone_outlined),
                label: Text(t.terminalUsarEsteAparelho),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
