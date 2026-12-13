import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/componentes/barra_acoes.dart';
import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/componentes/dialogo_texto.dart';
import '../../../core/apresentacao/componentes/linha_info.dart';
import '../../../core/apresentacao/componentes/lista_carregando.dart';
import '../../../core/apresentacao/componentes/selo_cor.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/tipografia.dart';
import '../../../core/apresentacao/estado_erro.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../autenticacao/domain/permissao.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/presentation/widgets/selo_status.dart';
import '../../ocorrencias/presentation/widgets/seletor_ocorrencias.dart';
import '../application/inqueritos.dart';
import '../domain/inquerito.dart';
import 'rotulos.dart';

/// Detalhe do inquérito; o Delegado vincula ocorrências e conclui enquanto está em andamento.
class TelaDetalheInquerito extends ConsumerStatefulWidget {
  const TelaDetalheInquerito({required this.inqueritoId, super.key});

  final String inqueritoId;

  @override
  ConsumerState<TelaDetalheInquerito> createState() => _TelaDetalheInqueritoState();
}

class _TelaDetalheInqueritoState extends ConsumerState<TelaDetalheInquerito> {
  var _enviando = false;

  DetalheInquerito get _notifier => ref.read(detalheInqueritoProvider(widget.inqueritoId).notifier);

  Future<void> _executar(Future<void> Function() acao, String sucesso) async {
    setState(() => _enviando = true);
    try {
      await acao();
      if (mounted) context.avisar(sucesso);
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroInqueritos(context.textos, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  Future<void> _vincular(Inquerito inquerito) async {
    final t = context.textos;
    final escolhidas = await escolherOcorrencias(
      context,
      titulo: t.vincularOcorrencias,
      multipla: true,
      status: const {StatusOcorrencia.validada},
      excluir: {for (final o in inquerito.ocorrencias) o.id},
    );
    if (escolhidas == null || !mounted) return;
    await _executar(
      () => _notifier.vincular([for (final o in escolhidas) o.id]),
      t.ocorrenciasVinculadasAviso(escolhidas.length),
    );
  }

  Future<void> _concluir() async {
    final t = context.textos;
    final relatorio = await pedirTexto(
      context,
      titulo: t.concluirInquerito,
      rotulo: t.campoRelatorioFinal,
      acao: t.concluir,
      aviso: t.concluirInqueritoAviso,
      tamanhoMaximo: tamanhoMaximoRelatorio,
      validar: (texto) => switch (validarRelatorio(texto)) {
        final erro? => mensagemErroInquerito(t, erro),
        null => null,
      },
    );
    if (relatorio == null || !mounted) return;
    await _executar(() => _notifier.concluir(relatorio), t.inqueritoConcluidoAviso);
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final provider = detalheInqueritoProvider(widget.inqueritoId);
    final podeGerir =
        ref.watch(sessaoAtualProvider)?.usuario.papel.pode(Permissao.gerirInqueritos) ?? false;
    final estado = ref.watch(provider);
    final inquerito = estado.value;
    return Scaffold(
      appBar: AppBar(title: Text(inquerito?.numero ?? t.inqueritoTitulo)),
      body: switch (estado) {
        AsyncValue(:final value?) => _conteudo(context, value),
        AsyncValue(:final error?) => EstadoErro(
          mensagem: mensagemErroInqueritos(t, error),
          aoTentarNovamente: () => ref.invalidate(provider),
        ),
        _ => const ListaCarregando(quantidade: 3),
      },
      bottomNavigationBar: inquerito != null && podeGerir && inquerito.status.aceitaAlteracao
          ? BarraAcoes(
              child: Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      key: const Key('inquerito.vincular'),
                      onPressed: _enviando ? null : () => _vincular(inquerito),
                      icon: const Icon(Icons.link),
                      label: Text(t.vincular),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton.icon(
                      key: const Key('inquerito.concluir'),
                      onPressed: _enviando ? null : _concluir,
                      icon: const Icon(Icons.task_alt),
                      label: Text(t.concluir),
                    ),
                  ),
                ],
              ),
            )
          : null,
    );
  }

  Widget _conteudo(BuildContext context, Inquerito i) {
    final t = context.textos;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        CartaoSecao(
          titulo: t.secaoDadosInquerito,
          icone: Icons.folder_outlined,
          acao: SeloCor(texto: i.status.rotulo(t), cor: i.status.cor(context.cores)),
          filhos: [
            LinhaInfo(
              icone: Icons.event_outlined,
              rotulo: t.rotuloAbertura,
              valor: context.dataHora(i.dataAbertura),
            ),
            if (i.concluidoEm case final concluidoEm?)
              LinhaInfo(
                icone: Icons.task_alt,
                rotulo: t.rotuloConclusao,
                valor: context.dataHora(concluidoEm),
              ),
            LinhaInfo(icone: Icons.notes, rotulo: t.campoEmenta, valor: i.ementa),
          ],
        ),
        CartaoSecao(
          titulo: t.ocorrenciasVinculadas(i.ocorrencias.length),
          icone: Icons.assignment_outlined,
          filhos: [
            if (i.ocorrencias.isEmpty) Text(t.inqueritoSemOcorrencias),
            for (final o in i.ocorrencias)
              ListTile(
                key: Key('inquerito.ocorrencia.${o.id}'),
                contentPadding: EdgeInsets.zero,
                title: Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(o.protocolo, style: estiloMono(context)),
                    SeloStatus(o.status),
                  ],
                ),
                subtitle: Text('${o.natureza} · ${o.localizacao}'),
              ),
          ],
        ),
        if (i.relatorioFinal case final relatorio?)
          CartaoSecao(
            titulo: t.campoRelatorioFinal,
            icone: Icons.description_outlined,
            filhos: [SelectableText(relatorio, key: const Key('inquerito.relatorio'))],
          ),
      ],
    );
  }
}
