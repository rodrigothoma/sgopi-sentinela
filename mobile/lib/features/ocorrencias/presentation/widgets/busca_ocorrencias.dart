import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../../../core/apresentacao/contexto.dart';
import '../../domain/ocorrencia.dart';

/// Espera depois da última letra antes de buscar, para não consultar a cada tecla.
const _esperaDigitacao = Duration(milliseconds: 400);

/// Anos para trás que o seletor de período permite escolher.
const _anosNoSeletor = 5;

/// Campo de busca (descrição ou local) e o botão "Filtros" (protocolo, natureza e
/// período do fato), usados na lista do Agente e na fila do Delegado.
class BarraBuscaOcorrencias extends StatefulWidget {
  const BarraBuscaOcorrencias({required this.busca, required this.aoMudar, super.key});

  final BuscaOcorrencias busca;
  final ValueChanged<BuscaOcorrencias> aoMudar;

  @override
  State<BarraBuscaOcorrencias> createState() => _BarraBuscaOcorrenciasState();
}

class _BarraBuscaOcorrenciasState extends State<BarraBuscaOcorrencias> {
  late final _texto = TextEditingController(text: widget.busca.texto);
  Timer? _espera;

  @override
  void didUpdateWidget(BarraBuscaOcorrencias anterior) {
    super.didUpdateWidget(anterior);
    // "Limpar filtros" vindo de fora também esvazia o campo.
    if (widget.busca.texto == null && _texto.text.trim().isNotEmpty && _espera == null) {
      _texto.clear();
    }
  }

  @override
  void dispose() {
    _espera?.cancel();
    _texto.dispose();
    super.dispose();
  }

  BuscaOcorrencias _comTexto(String texto) => BuscaOcorrencias.de(
    texto: texto,
    protocolo: widget.busca.protocolo,
    natureza: widget.busca.natureza,
    de: widget.busca.de,
    ate: widget.busca.ate,
  );

  void _aoDigitar(String texto) {
    setState(() {}); // mostra ou esconde o "x"
    _espera?.cancel();
    _espera = Timer(_esperaDigitacao, () {
      _espera = null;
      widget.aoMudar(_comTexto(texto));
    });
  }

  void _limparTexto() {
    _espera?.cancel();
    _espera = null;
    _texto.clear();
    widget.aoMudar(_comTexto(''));
  }

  Future<void> _abrirFiltros() async {
    final nova = await showModalBottomSheet<BuscaOcorrencias>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _FolhaFiltros(widget.busca.copiaComTexto(_texto.text)),
    );
    if (nova != null) widget.aoMudar(nova);
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final avancados = widget.busca.filtrosAvancados;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              key: const Key('busca.texto'),
              controller: _texto,
              onChanged: _aoDigitar,
              maxLength: tamanhoMaximoBusca,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: t.buscarOcorrencias,
                counterText: '',
                isDense: true,
                prefixIcon: const Icon(Icons.search),
                suffixIcon: _texto.text.isEmpty
                    ? null
                    : IconButton(
                        tooltip: t.limparFiltros,
                        icon: const Icon(Icons.clear),
                        onPressed: _limparTexto,
                      ),
              ),
            ),
          ),
          const SizedBox(width: 8),
          IconButton.filledTonal(
            key: const Key('busca.filtros'),
            tooltip: t.filtros,
            onPressed: _abrirFiltros,
            icon: Badge.count(
              count: avancados,
              isLabelVisible: avancados > 0,
              child: const Icon(Icons.tune),
            ),
          ),
        ],
      ),
    );
  }
}

extension on BuscaOcorrencias {
  BuscaOcorrencias copiaComTexto(String texto) =>
      BuscaOcorrencias.de(texto: texto, protocolo: protocolo, natureza: natureza, de: de, ate: ate);
}

class _FolhaFiltros extends StatefulWidget {
  const _FolhaFiltros(this.busca);

  final BuscaOcorrencias busca;

  @override
  State<_FolhaFiltros> createState() => _FolhaFiltrosState();
}

class _FolhaFiltrosState extends State<_FolhaFiltros> {
  late final _protocolo = TextEditingController(text: widget.busca.protocolo);
  late final _natureza = TextEditingController(text: widget.busca.natureza);
  late DateTimeRange? _periodo = switch ((widget.busca.de, widget.busca.ate)) {
    (final de?, final ate?) => DateTimeRange(
      start: DateUtils.dateOnly(de),
      end: DateUtils.dateOnly(ate),
    ),
    _ => null,
  };

  @override
  void dispose() {
    _protocolo.dispose();
    _natureza.dispose();
    super.dispose();
  }

  Future<void> _escolherPeriodo() async {
    final hoje = DateTime.now();
    final escolhido = await showDateRangePicker(
      context: context,
      firstDate: DateTime(hoje.year - _anosNoSeletor),
      lastDate: hoje,
      initialDateRange: _periodo,
    );
    if (escolhido != null) setState(() => _periodo = escolhido);
  }

  /// Do início do primeiro dia ao último instante do último, no fuso do aparelho.
  BuscaOcorrencias _montar({required bool limpar}) {
    final p = limpar ? null : _periodo;
    final fim = p?.end;
    return BuscaOcorrencias.de(
      texto: widget.busca.texto,
      protocolo: limpar ? null : _protocolo.text,
      natureza: limpar ? null : _natureza.text,
      de: p == null ? null : DateUtils.dateOnly(p.start),
      ate: fim == null
          ? null
          : DateUtils.dateOnly(fim).add(const Duration(days: 1, milliseconds: -1)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final t = context.textos;
    final local = MaterialLocalizations.of(context);
    final periodo = _periodo;
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, 16 + MediaQuery.viewInsetsOf(context).bottom),
      child: SafeArea(
        child: Column(
          key: const Key('busca.folha'),
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(t.filtros, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            TextField(
              key: const Key('busca.protocolo'),
              controller: _protocolo,
              maxLength: tamanhoMaximoBusca,
              decoration: InputDecoration(labelText: t.campoProtocolo, counterText: ''),
            ),
            const SizedBox(height: 8),
            TextField(
              key: const Key('busca.natureza'),
              controller: _natureza,
              maxLength: tamanhoMaximoBusca,
              decoration: InputDecoration(labelText: t.campoNatureza, counterText: ''),
            ),
            ListTile(
              key: const Key('busca.periodo'),
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.date_range),
              title: Text(t.campoPeriodoFato),
              subtitle: Text(
                periodo == null
                    ? t.qualquerData
                    : '${local.formatShortDate(periodo.start)} – ${local.formatShortDate(periodo.end)}',
              ),
              trailing: periodo == null
                  ? null
                  : IconButton(
                      tooltip: t.limparFiltros,
                      icon: const Icon(Icons.clear),
                      onPressed: () => setState(() => _periodo = null),
                    ),
              onTap: _escolherPeriodo,
            ),
            const SizedBox(height: 8),
            Wrap(
              alignment: WrapAlignment.end,
              spacing: 8,
              runSpacing: 8,
              children: [
                TextButton(
                  key: const Key('busca.limpar'),
                  onPressed: () => Navigator.of(context).pop(_montar(limpar: true)),
                  child: Text(t.limparFiltros),
                ),
                FilledButton(
                  key: const Key('busca.aplicar'),
                  onPressed: () => Navigator.of(context).pop(_montar(limpar: false)),
                  child: Text(t.aplicar),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
