import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/componentes/barra_acoes.dart';
import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/componentes/dialogo_texto.dart';
import '../../../core/apresentacao/componentes/estado_vazio.dart';
import '../../../core/apresentacao/componentes/linha_info.dart';
import '../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../core/apresentacao/componentes/selo_cor.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/estado_erro.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../autenticacao/domain/permissao.dart';
import '../../ocorrencias/application/detalhe_ocorrencia.dart';
import '../application/medidas.dart';
import '../domain/medida.dart';
import 'rotulos.dart';
import 'widgets/dialogo_renovar.dart';

/// Detalhe da medida, lido da lista (o backend não tem `GET` de uma medida só).
/// O Delegado renova ou revoga enquanto ela está vigente.
class TelaDetalheMedida extends ConsumerStatefulWidget {
  const TelaDetalheMedida({required this.medidaId, super.key});

  final String medidaId;

  @override
  ConsumerState<TelaDetalheMedida> createState() => _TelaDetalheMedidaState();
}

class _TelaDetalheMedidaState extends ConsumerState<TelaDetalheMedida> {
  var _enviando = false;

  Future<void> _executar(Future<void> Function() acao, String sucesso) async {
    setState(() => _enviando = true);
    try {
      await acao();
      if (mounted) context.avisar(sucesso);
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroMedidas(context.textos, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  Future<void> _renovar() async {
    final t = context.textos;
    final pedido = await pedirRenovacao(context);
    if (pedido == null || !mounted) return;
    await _executar(
      () => ref
          .read(medidasProvider.notifier)
          .renovar(widget.medidaId, pedido.dias, pedido.justificativa),
      t.medidaRenovadaAviso,
    );
  }

  Future<void> _revogar() async {
    final t = context.textos;
    final motivo = await pedirTexto(
      context,
      titulo: t.revogarMedida,
      rotulo: t.campoMotivo,
      acao: t.revogar,
      aviso: t.revogarMedidaAviso,
      tamanhoMaximo: tamanhoMaximoTextoMedida,
      validar: (texto) => switch (validarTextoMedida(texto)) {
        final erro? => mensagemErroMedida(t, erro),
        null => null,
      },
    );
    if (motivo == null || !mounted) return;
    await _executar(
      () => ref.read(medidasProvider.notifier).revogar(widget.medidaId, motivo),
      t.medidaRevogadaAviso,
    );
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final podeGerir =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.gerirMedidas) ?? false;
    final estado = ref.watch(medidasProvider);
    final medida = estado.value?.where((m) => m.id == widget.medidaId).firstOrNull;
    return Scaffold(
      appBar: AppBar(title: Text(medida?.numero ?? t.medidaTitulo)),
      body: switch (estado) {
        AsyncValue(hasValue: true) when medida != null => _conteudo(context, medida),
        AsyncValue(hasValue: true) => EstadoVazio(
          icone: Icons.search_off,
          titulo: t.medidaNaoEncontrada,
        ),
        AsyncValue(:final error?) => EstadoErro(
          mensagem: mensagemErroMedidas(t, error),
          aoTentarNovamente: () => ref.invalidate(medidasProvider),
        ),
        _ => const ListaCarregando(quantidade: 3),
      },
      bottomNavigationBar: medida != null && podeGerir && medida.status.vigente
          ? BarraAcoes(
              child: Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      key: const Key('medida.revogar'),
                      onPressed: _enviando ? null : _revogar,
                      icon: const Icon(Icons.block),
                      label: Text(t.revogar),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton.icon(
                      key: const Key('medida.renovar'),
                      onPressed: _enviando ? null : _renovar,
                      icon: const Icon(Icons.update),
                      label: Text(t.renovar),
                    ),
                  ),
                ],
              ),
            )
          : null,
    );
  }

  Widget _conteudo(BuildContext context, MedidaProtetiva m) {
    final t = context.textos;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        CartaoSecao(
          titulo: t.secaoVigencia,
          icone: Icons.event_outlined,
          acao: SeloCor(texto: m.status.rotulo(t), cor: m.status.cor(context.cores)),
          filhos: [
            LinhaInfo(
              icone: Icons.play_arrow_outlined,
              rotulo: t.campoDataInicio,
              valor: context.dia(m.dataInicio),
            ),
            LinhaInfo(
              icone: Icons.event_busy_outlined,
              rotulo: t.rotuloVencimento,
              valor: m.status.vigente
                  ? t.venceEm(context.dia(m.dataVencimento), m.diasRestantes)
                  : context.dia(m.dataVencimento),
              estiloValor: m.venceEmBreve
                  ? TextStyle(color: context.cores.perigo, fontWeight: FontWeight.w700)
                  : null,
            ),
            LinhaInfo(icone: Icons.timelapse, rotulo: t.campoPrazo, valor: t.dias(m.prazoDias)),
          ],
        ),
        _Partes(m),
        CartaoSecao(
          titulo: t.secaoRestricoes,
          icone: Icons.shield_outlined,
          filhos: [
            for (final tipo in m.tipos)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 2),
                child: Text('• ${tipo.rotulo(t)}'),
              ),
            if (m.distanciaMinimaMetros case final metros?)
              LinhaInfo(
                icone: Icons.social_distance,
                rotulo: t.campoDistancia,
                valor: t.metros(metros),
              ),
            if (m.condicoes case final condicoes?)
              LinhaInfo(icone: Icons.notes, rotulo: t.campoCondicoes, valor: condicoes),
          ],
        ),
        if (m.justificativaRenovacao != null || m.motivoRevogacao != null)
          CartaoSecao(
            titulo: t.secaoHistoricoMedida,
            icone: Icons.history,
            filhos: [
              if (m.justificativaRenovacao case final justificativa?)
                LinhaInfo(icone: Icons.update, rotulo: t.campoJustificativa, valor: justificativa),
              if (m.motivoRevogacao case final motivo?)
                LinhaInfo(icone: Icons.block, rotulo: t.campoMotivo, valor: motivo),
            ],
          ),
      ],
    );
  }
}

/// Vítima e agressor pelo nome, lidos da ocorrência de origem. Quem não pode abrir
/// a ocorrência (403) vê só "—" no lugar dos nomes.
class _Partes extends ConsumerWidget {
  const _Partes(this.medida);

  final MedidaProtetiva medida;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = context.textos;
    final ocorrencia = ref.watch(detalheOcorrenciaProvider(medida.ocorrenciaId)).value;
    String nome(String id) =>
        ocorrencia?.envolvidos.where((e) => e.id == id).firstOrNull?.nome ?? '—';
    return CartaoSecao(
      titulo: t.secaoPartes,
      icone: Icons.people_outline,
      filhos: [
        if (ocorrencia != null)
          LinhaInfo(
            icone: Icons.assignment_outlined,
            rotulo: t.rotuloOcorrenciaOrigem,
            valor: ocorrencia.numeroProtocolo,
          ),
        LinhaInfo(icone: Icons.person_outline, rotulo: t.tipoVitima, valor: nome(medida.vitimaId)),
        LinhaInfo(
          icone: Icons.person_off_outlined,
          rotulo: t.rotuloAgressor,
          valor: nome(medida.agressorId),
        ),
      ],
    );
  }
}
