import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../../core/apresentacao/componentes/barra_acoes.dart';
import '../../../core/apresentacao/componentes/cartao_secao.dart';
import '../../../core/apresentacao/contexto.dart';
import '../../../core/apresentacao/design/tipografia.dart';
import '../../../core/apresentacao/rotas.dart';
import '../../ocorrencias/application/detalhe_ocorrencia.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/presentation/rotulos.dart';
import '../../ocorrencias/presentation/widgets/seletor_ocorrencias.dart';
import '../application/dependencias.dart';
import '../application/medidas.dart';
import '../domain/medida.dart';
import 'rotulos.dart';

/// Prazo sugerido ao abrir o formulário; o Delegado pode trocar.
const _prazoSugeridoDias = 90;

/// UC12: o Delegado escolhe a ocorrência, a vítima e o agressor entre os envolvidos,
/// as restrições e o prazo.
class TelaConcederMedida extends ConsumerStatefulWidget {
  const TelaConcederMedida({super.key});

  @override
  ConsumerState<TelaConcederMedida> createState() => _TelaConcederMedidaState();
}

class _TelaConcederMedidaState extends ConsumerState<TelaConcederMedida> {
  final _prazo = TextEditingController(text: '$_prazoSugeridoDias');
  final _distancia = TextEditingController();
  final _condicoes = TextEditingController();
  OcorrenciaResumo? _ocorrencia;
  String? _vitimaId;
  String? _agressorId;
  final _tipos = <TipoRestricao>{};
  late DateTime _inicio = ref.read(relogioProvider).agora();
  Set<ErroMedida> _erros = const {};
  var _enviando = false;

  @override
  void dispose() {
    _prazo.dispose();
    _distancia.dispose();
    _condicoes.dispose();
    super.dispose();
  }

  DadosConcessao get _dados => DadosConcessao(
    ocorrenciaId: _ocorrencia?.id,
    vitimaId: _vitimaId,
    agressorId: _agressorId,
    tipos: _tipos,
    prazoDias: int.tryParse(_prazo.text.trim()),
    dataInicio: _inicio,
    distanciaMinimaMetros: _tipos.contains(TipoRestricao.limiteDistanciaMetros)
        ? int.tryParse(_distancia.text.trim())
        : null,
    condicoes: _condicoes.text,
  );

  Future<void> _escolherOcorrencia() async {
    final escolhida = await escolherOcorrencias(
      context,
      titulo: context.textos.escolherOcorrencia,
      multipla: false,
    );
    if (escolhida == null || escolhida.isEmpty || !mounted) return;
    setState(() {
      _ocorrencia = escolhida.single;
      _vitimaId = null;
      _agressorId = null;
    });
  }

  Future<void> _escolherInicio() async {
    final hoje = ref.read(relogioProvider).agora();
    final escolhido = await showDatePicker(
      context: context,
      initialDate: _inicio,
      firstDate: hoje.subtract(const Duration(days: 365)),
      lastDate: hoje.add(const Duration(days: 365)),
    );
    if (escolhido != null && mounted) setState(() => _inicio = escolhido);
  }

  Future<void> _conceder() async {
    final t = context.textos;
    final dados = _dados;
    setState(() => _erros = dados.validar());
    if (_erros.isNotEmpty) return;
    setState(() => _enviando = true);
    try {
      final medida = await ref.read(concederMedidaProvider).executar(dados);
      ref.invalidate(medidasProvider);
      if (!mounted) return;
      context.avisar(t.medidaConcedida(medida.numero));
      context.pushReplacement(Rotas.medida(medida.id));
    } on Exception catch (erro) {
      if (mounted) context.avisar(mensagemErroMedidas(t, erro));
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  Widget _erro(ErroMedida erro) => _erros.contains(erro)
      ? Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text(
            mensagemErroMedida(context.textos, erro),
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        )
      : const SizedBox.shrink();

  String? _erroCampo(ErroMedida erro) =>
      _erros.contains(erro) ? mensagemErroMedida(context.textos, erro) : null;

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    return Scaffold(
      appBar: AppBar(title: Text(t.concederMedida)),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          _secaoOcorrencia(context),
          if (_ocorrencia case final ocorrencia?) _secaoPartes(context, ocorrencia.id),
          _secaoRestricoes(context),
          _secaoVigencia(context),
        ],
      ),
      bottomNavigationBar: BarraAcoes(
        child: FilledButton.icon(
          key: const Key('conceder.enviar'),
          onPressed: _enviando ? null : _conceder,
          icon: const Icon(Icons.shield),
          label: Text(t.conceder),
        ),
      ),
    );
  }

  Widget _secaoOcorrencia(BuildContext context) {
    final t = context.textos;
    final ocorrencia = _ocorrencia;
    return CartaoSecao(
      titulo: t.rotuloOcorrenciaOrigem,
      icone: Icons.assignment_outlined,
      filhos: [
        if (ocorrencia != null)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(ocorrencia.numeroProtocolo, style: estiloMono(context)),
            subtitle: Text('${ocorrencia.natureza} · ${ocorrencia.localizacao}'),
          ),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            key: const Key('conceder.ocorrencia'),
            onPressed: _escolherOcorrencia,
            icon: const Icon(Icons.search),
            label: Text(ocorrencia == null ? t.escolherOcorrencia : t.trocarOcorrencia),
          ),
        ),
        _erro(ErroMedida.semOcorrencia),
      ],
    );
  }

  Widget _secaoPartes(BuildContext context, String ocorrenciaId) {
    final t = context.textos;
    final detalhe = ref.watch(detalheOcorrenciaProvider(ocorrenciaId));
    final envolvidos = [
      for (final e in detalhe.value?.envolvidos ?? const <Envolvido>[])
        if (e.id != null) e,
    ];
    Widget escolha(String prefixo, String? atual, ValueChanged<String> aoEscolher) => Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final e in envolvidos)
          ChoiceChip(
            key: Key('conceder.$prefixo.${e.id}'),
            label: Text('${e.nome} (${e.tipo.rotulo(t)})'),
            selected: atual == e.id,
            onSelected: (_) => setState(() => aoEscolher(e.id!)),
          ),
      ],
    );
    return CartaoSecao(
      titulo: t.secaoPartes,
      icone: Icons.people_outline,
      filhos: switch (detalhe) {
        AsyncValue(hasValue: true) when envolvidos.isEmpty => [Text(t.ocorrenciaSemEnvolvidos)],
        AsyncValue(hasValue: true) => [
          Text(t.tipoVitima, style: Theme.of(context).textTheme.labelLarge),
          const SizedBox(height: 4),
          escolha('vitima', _vitimaId, (id) => _vitimaId = id),
          _erro(ErroMedida.semVitima),
          const SizedBox(height: 12),
          Text(t.rotuloAgressor, style: Theme.of(context).textTheme.labelLarge),
          const SizedBox(height: 4),
          escolha('agressor', _agressorId, (id) => _agressorId = id),
          _erro(ErroMedida.semAgressor),
          _erro(ErroMedida.vitimaIgualAgressor),
        ],
        AsyncValue(:final error?) => [Text(mensagemDeErro(t, error))],
        _ => [const LinearProgressIndicator()],
      },
    );
  }

  Widget _secaoRestricoes(BuildContext context) {
    final t = context.textos;
    return CartaoSecao(
      titulo: t.secaoRestricoes,
      icone: Icons.shield_outlined,
      filhos: [
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final tipo in TipoRestricao.values)
              FilterChip(
                key: Key('conceder.tipo.${tipo.name}'),
                label: Text(tipo.rotulo(t)),
                selected: _tipos.contains(tipo),
                onSelected: (marcado) =>
                    setState(() => marcado ? _tipos.add(tipo) : _tipos.remove(tipo)),
              ),
          ],
        ),
        _erro(ErroMedida.semRestricao),
        if (_tipos.contains(TipoRestricao.limiteDistanciaMetros)) ...[
          const SizedBox(height: 12),
          TextField(
            key: const Key('conceder.distancia'),
            controller: _distancia,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(
              labelText: t.campoDistancia,
              suffixText: 'm',
              errorText: _erroCampo(ErroMedida.distanciaInvalida),
            ),
          ),
        ],
        const SizedBox(height: 12),
        TextField(
          key: const Key('conceder.condicoes'),
          controller: _condicoes,
          minLines: 2,
          maxLines: 6,
          maxLength: tamanhoMaximoTextoMedida,
          decoration: InputDecoration(
            labelText: t.campoCondicoes,
            errorText: _erroCampo(ErroMedida.condicoesLongas),
          ),
        ),
      ],
    );
  }

  Widget _secaoVigencia(BuildContext context) {
    final t = context.textos;
    return CartaoSecao(
      titulo: t.secaoVigencia,
      icone: Icons.event_outlined,
      filhos: [
        TextField(
          key: const Key('conceder.prazo'),
          controller: _prazo,
          keyboardType: TextInputType.number,
          decoration: InputDecoration(
            labelText: t.campoPrazo,
            suffixText: t.unidadeDias,
            errorText: _erroCampo(ErroMedida.prazoInvalido),
          ),
        ),
        const SizedBox(height: 8),
        ListTile(
          key: const Key('conceder.inicio'),
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.play_arrow_outlined),
          title: Text(t.campoDataInicio),
          subtitle: Text(context.dia(_inicio)),
          trailing: const Icon(Icons.edit_calendar_outlined),
          onTap: _escolherInicio,
        ),
      ],
    );
  }
}
