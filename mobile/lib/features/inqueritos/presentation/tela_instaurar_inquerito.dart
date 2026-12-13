import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/componentes/barra_acoes.dart';
import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/widgets/seletor_ocorrencias.dart';
import '../application/dependencias.dart';
import '../application/inqueritos.dart';
import '../domain/inquerito.dart';
import 'rotulos.dart';

/// UC08: o Delegado abre o inquérito com a ementa e, opcionalmente, ocorrências validadas.
class TelaInstaurarInquerito extends ConsumerStatefulWidget {
  const TelaInstaurarInquerito({super.key});

  @override
  ConsumerState<TelaInstaurarInquerito> createState() => _TelaInstaurarInqueritoState();
}

class _TelaInstaurarInqueritoState extends ConsumerState<TelaInstaurarInquerito> {
  final _ementa = TextEditingController();
  final _ocorrencias = <String, OcorrenciaResumo>{};
  String? _erroEmenta;
  var _enviando = false;

  @override
  void dispose() {
    _ementa.dispose();
    super.dispose();
  }

  Future<void> _adicionar() async {
    final escolhidas = await escolherOcorrencias(
      context,
      titulo: context.textos.ocorrenciasIniciais,
      multipla: true,
      status: const {StatusOcorrencia.validada},
      excluir: _ocorrencias.keys.toSet(),
    );
    if (escolhidas == null || !mounted) return;
    setState(() => _ocorrencias.addAll({for (final o in escolhidas) o.id: o}));
  }

  Future<void> _instaurar() async {
    final t = context.textos;
    final erro = validarEmenta(_ementa.text);
    setState(() => _erroEmenta = erro == null ? null : mensagemErroInquerito(t, erro));
    if (erro != null) return;
    setState(() => _enviando = true);
    try {
      final inquerito = await ref
          .read(instaurarInqueritoProvider)
          .executar(_ementa.text, _ocorrencias.keys.toList());
      ref.invalidate(listaInqueritosProvider);
      if (!mounted) return;
      context.avisar(t.inqueritoInstaurado(inquerito.numero));
      context.pushReplacement(Rotas.inquerito(inquerito.id));
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroInqueritos(t, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return Scaffold(
      appBar: AppBar(title: Text(t.instaurarInquerito)),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          CartaoSecao(
            titulo: t.campoEmenta,
            icone: Icons.notes,
            filhos: [
              TextField(
                key: const Key('instaurar.ementa'),
                controller: _ementa,
                minLines: 3,
                maxLines: 10,
                maxLength: tamanhoMaximoEmenta,
                decoration: InputDecoration(
                  hintText: t.ementaDica,
                  errorText: _erroEmenta,
                  counterText: '',
                ),
              ),
            ],
          ),
          CartaoSecao(
            titulo: t.ocorrenciasIniciais,
            icone: Icons.assignment_outlined,
            filhos: [
              Text(
                t.ocorrenciasIniciaisDica,
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: Theme.of(context).colorScheme.onSurfaceVariant),
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final o in _ocorrencias.values)
                    InputChip(
                      key: Key('instaurar.ocorrencia.${o.id}'),
                      label: Text(o.numeroProtocolo),
                      onDeleted: () => setState(() => _ocorrencias.remove(o.id)),
                    ),
                ],
              ),
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  key: const Key('instaurar.adicionar'),
                  onPressed: _adicionar,
                  icon: const Icon(Icons.add_link),
                  label: Text(t.escolherOcorrencias),
                ),
              ),
            ],
          ),
        ],
      ),
      bottomNavigationBar: BarraAcoes(
        child: FilledButton.icon(
          key: const Key('instaurar.enviar'),
          onPressed: _enviando ? null : _instaurar,
          icon: const Icon(Icons.gavel),
          label: Text(t.instaurar),
        ),
      ),
    );
  }
}
