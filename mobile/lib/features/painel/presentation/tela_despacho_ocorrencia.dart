import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/componentes/estado_vazio.dart';
import '../../../core/apresentacao/componentes/linha_info.dart';
import '../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/tipografia.dart';
import '../../../core/apresentacao/estado_erro.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../autenticacao/domain/permissao.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/widgets/selo_prioridade.dart';
import '../../ocorrencias/presentation/widgets/selo_status.dart';
import '../application/dependencias.dart';
import '../application/painel.dart';
import '../domain/despacho.dart';
import '../domain/viatura.dart';
import 'rotulos.dart';
import 'widgets/secao_sugestoes.dart';
import 'widgets/selos_viatura.dart';

/// UC02: escolhe a viatura para a ocorrência validada, manda apoio para a que já está
/// em atendimento e encerra o atendimento com o desfecho.
class TelaDespachoOcorrencia extends ConsumerStatefulWidget {
  const TelaDespachoOcorrencia({required this.ocorrenciaId, super.key});

  final String ocorrenciaId;

  @override
  ConsumerState<TelaDespachoOcorrencia> createState() => _TelaDespachoOcorrenciaState();
}

class _TelaDespachoOcorrenciaState extends ConsumerState<TelaDespachoOcorrencia> {
  final _observacoes = TextEditingController();
  final _desfecho = TextEditingController();
  var _enviando = false;
  String? _erroDesfecho;

  @override
  void dispose() {
    _observacoes.dispose();
    _desfecho.dispose();
    super.dispose();
  }

  Future<bool> _confirmar(String mensagem) async =>
      await showDialog<bool>(
        context: context,
        builder: (contexto) => AlertDialog(
          content: Text(mensagem),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(contexto).pop(false),
              child: Text(contexto.textos.cancelar),
            ),
            FilledButton(
              key: const Key('despacho.confirmar'),
              onPressed: () => Navigator.of(contexto).pop(true),
              child: Text(contexto.textos.confirmar),
            ),
          ],
        ),
      ) ??
      false;

  /// Roda a ação com os botões travados; `true` se deu certo (o erro já foi avisado).
  Future<bool> _executar(Future<void> Function() acao) async {
    setState(() => _enviando = true);
    try {
      await acao();
      return true;
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroPainel(context.textos, erro));
      return false;
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  Future<void> _despachar(OcorrenciaResumo ocorrencia, Viatura viatura) async {
    final t = context.textos;
    if (!await _confirmar(t.despacharConfirmacao(viatura.prefixo, ocorrencia.numeroProtocolo))) {
      return;
    }
    late OrdemDespacho ordem;
    final certo = await _executar(() async {
      ordem = await ref
          .read(painelProvider.notifier)
          .despachar(
            ocorrenciaId: ocorrencia.id,
            viaturaId: viatura.id,
            observacoes: _observacoes.text,
          );
    });
    ref.invalidate(sugestoesProvider(ocorrencia.id));
    if (!certo || !mounted) return;
    _observacoes.clear();
    context.avisar(t.ordemEmitida(ordem.numero, viatura.prefixo));
  }

  Future<void> _encerrar(OcorrenciaResumo ocorrencia) async {
    final t = context.textos;
    final erro = validarDesfecho(_desfecho.text);
    setState(
      () => _erroDesfecho = erro == null ? null : mensagemErroPainel(t, DespachoInvalido(erro)),
    );
    if (erro != null || !await _confirmar(t.encerrarConfirmacao(ocorrencia.numeroProtocolo))) {
      return;
    }
    final certo = await _executar(
      () => ref.read(painelProvider.notifier).encerrar(ocorrencia.id, _desfecho.text),
    );
    if (!certo || !mounted) return;
    context.avisar(t.atendimentoEncerrado);
    context.pop();
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final estado = ref.watch(painelProvider);
    // O Delegado acompanha e encerra, mas não despacha (como no web).
    final podeDespachar =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.despacharViatura) ?? false;
    return Scaffold(
      appBar: AppBar(title: Text(podeDespachar ? t.despachoTitulo : t.atendimentoTitulo)),
      body: switch (estado) {
        AsyncValue(:final value?) => switch (value.ocorrencia(widget.ocorrenciaId)) {
          final ocorrencia? => _conteudo(value, ocorrencia, podeDespachar: podeDespachar),
          null => EstadoVazio(
            icone: Icons.search_off,
            titulo: t.ocorrenciaForaDoPainel,
            mensagem: t.ocorrenciaForaDoPainelDica,
          ),
        },
        AsyncValue(:final error?) => EstadoErro(
          mensagem: mensagemErroPainel(t, error),
          aoTentarNovamente: () => ref.invalidate(painelProvider),
        ),
        _ => const ListaCarregando(quantidade: 3),
      },
    );
  }

  Widget _conteudo(
    EstadoPainel estado,
    OcorrenciaResumo ocorrencia, {
    required bool podeDespachar,
  }) {
    final t = context.textos;
    final emAtendimento = ocorrencia.status == StatusOcorrencia.emAtendimento;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        _Cabecalho(ocorrencia),
        if (emAtendimento) _OrdensAtivas(estado, ocorrencia.id),
        if (!podeDespachar && !emAtendimento)
          ListTile(
            key: const Key('despacho.aguardandoCentral'),
            contentPadding: EdgeInsets.zero,
            leading: Icon(Icons.hourglass_top, color: context.cores.aviso),
            title: Text(t.aguardandoDespachoCentral),
          ),
        if (podeDespachar)
          CartaoSecao(
            titulo: emAtendimento ? t.secaoApoio : t.secaoSugestoes,
            icone: Icons.local_police_outlined,
            filhos: [
              TextField(
                key: const Key('despacho.observacoes'),
                controller: _observacoes,
                minLines: 1,
                maxLines: 4,
                maxLength: tamanhoMaximoObservacoes,
                decoration: InputDecoration(labelText: t.campoObservacoes, counterText: ''),
              ),
              SecaoSugestoes(
                ocorrenciaId: ocorrencia.id,
                enviando: _enviando,
                aoDespachar: (v) => _despachar(ocorrencia, v),
              ),
            ],
          ),
        if (emAtendimento)
          CartaoSecao(
            titulo: t.secaoEncerrar,
            icone: Icons.flag_outlined,
            filhos: [
              TextField(
                key: const Key('despacho.desfecho'),
                controller: _desfecho,
                minLines: 3,
                maxLines: 8,
                decoration: InputDecoration(labelText: t.campoDesfecho, errorText: _erroDesfecho),
              ),
              const SizedBox(height: 12),
              Align(
                alignment: Alignment.centerRight,
                child: FilledButton.icon(
                  key: const Key('despacho.encerrar'),
                  onPressed: _enviando ? null : () => _encerrar(ocorrencia),
                  icon: const Icon(Icons.flag),
                  label: Text(t.acaoEncerrar),
                ),
              ),
            ],
          ),
      ],
    );
  }
}

class _Cabecalho extends StatelessWidget {
  const _Cabecalho(this.ocorrencia);

  final OcorrenciaResumo ocorrencia;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final tema = Theme.of(context);
    final o = ocorrencia;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 4,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(o.numeroProtocolo, style: estiloMono(context, base: tema.textTheme.labelLarge)),
              SeloStatus(o.status),
              SeloPrioridade(o.prioridade),
            ],
          ),
          const SizedBox(height: 6),
          Text(o.natureza, style: tema.textTheme.titleLarge),
          LinhaInfo(icone: Icons.place_outlined, rotulo: t.rotuloLocal, valor: o.localizacao),
          LinhaInfo(
            icone: Icons.schedule,
            rotulo: t.rotuloFato,
            valor: context.dataHora(o.dataHoraFato),
          ),
        ],
      ),
    );
  }
}

class _OrdensAtivas extends StatelessWidget {
  const _OrdensAtivas(this.estado, this.ocorrenciaId);

  final EstadoPainel estado;
  final String ocorrenciaId;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final tema = Theme.of(context);
    return CartaoSecao(
      titulo: t.secaoOrdensAtivas,
      icone: Icons.assignment_turned_in_outlined,
      filhos: [
        for (final ordem in estado.ordensDa(ocorrenciaId))
          ListTile(
            key: Key('despacho.ordem.${ordem.id}'),
            contentPadding: EdgeInsets.zero,
            title: Text(
              '${ordem.numero} · ${estado.viatura(ordem.viaturaId)?.prefixo ?? ''}',
              style: estiloMono(context, base: tema.textTheme.titleSmall),
            ),
            subtitle: Wrap(
              spacing: 8,
              runSpacing: 4,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  '${ordem.apoio ? t.ordemApoio : t.ordemPrincipal} · ${context.hora(ordem.criadaEm)}',
                ),
                if (estado.viatura(ordem.viaturaId) case final viatura?)
                  SeloSituacaoViatura(viatura.situacao),
              ],
            ),
          ),
      ],
    );
  }
}
