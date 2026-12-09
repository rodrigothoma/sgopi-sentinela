import 'dart:async';

import 'package:riverpod/riverpod.dart';

import '../../tempo_real/application/conexao_tempo_real.dart';
import '../../tempo_real/domain/tempo_real.dart';
import '../domain/enums.dart';
import '../domain/ocorrencia.dart';
import 'dependencias.dart';

const tamanhoPaginaOcorrencias = 20;

final class EstadoListaOcorrencias {
  const EstadoListaOcorrencias({
    required this.itens,
    required this.total,
    this.carregandoMais = false,
    this.erroAoCarregarMais,
  });

  final List<OcorrenciaResumo> itens;
  final int total;
  final bool carregandoMais;
  final Object? erroAoCarregarMais;

  bool get temMais => itens.length < total;

  EstadoListaOcorrencias copiar({
    List<OcorrenciaResumo>? itens,
    int? total,
    bool? carregandoMais,
    Object? erroAoCarregarMais,
  }) => EstadoListaOcorrencias(
    itens: itens ?? this.itens,
    total: total ?? this.total,
    carregandoMais: carregandoMais ?? this.carregandoMais,
    erroAoCarregarMais: erroAoCarregarMais,
  );
}

/// Lista paginada por filtro: "Minhas ocorrências" do Agente e fila do Delegado.
final listaOcorrenciasProvider =
    AsyncNotifierProvider.family<ListaOcorrencias, EstadoListaOcorrencias, FiltroOcorrencias>(
      ListaOcorrencias.new,
      isAutoDispose: true,
    );

class ListaOcorrencias extends AsyncNotifier<EstadoListaOcorrencias> {
  ListaOcorrencias(this.filtro);

  final FiltroOcorrencias filtro;

  bool get _escutaNovasNaFila =>
      !filtro.somenteMinhas && filtro.status.contains(StatusOcorrencia.aguardandoRevisao);

  @override
  Future<EstadoListaOcorrencias> build() async {
    if (_escutaNovasNaFila) {
      final conexao = ref.watch(conexaoTempoRealProvider);
      final eventos = conexao.eventos.listen(_aoEvento);
      final reconexoes = conexao.reconexoes.listen((_) => ref.invalidateSelf());
      ref.onDispose(() {
        unawaited(eventos.cancel());
        unawaited(reconexoes.cancel());
      });
    }
    final pagina = await ref
        .read(repositorioOcorrenciasProvider)
        .listar(filtro, limite: tamanhoPaginaOcorrencias, deslocamento: 0);
    return EstadoListaOcorrencias(itens: pagina.itens, total: pagina.total);
  }

  void _aoEvento(EventoTempoReal evento) {
    if (evento.tipo != eventoOcorrenciaCriada) return;
    final atual = state.value;
    if (atual == null) return;
    if (!filtro.busca.vazia) {
      ref.invalidateSelf();
      return;
    }
    final nova = resumoDeEventoOcorrencia(evento.dados, ocorridoEm: evento.ocorridoEm);
    if (nova == null) {
      ref.invalidateSelf();
      return;
    }
    final atualizados = inserirOrdenadoNaFila(atual.itens, nova);
    if (atualizados.length == atual.itens.length) return;
    state = AsyncData(atual.copiar(itens: atualizados, total: atual.total + 1));
  }

  /// Rolagem infinita: busca a próxima página e mantém a atual se falhar.
  Future<void> carregarMais() async {
    final atual = state.value;
    if (atual == null || atual.carregandoMais || !atual.temMais) return;
    state = AsyncData(atual.copiar(carregandoMais: true));
    try {
      final pagina = await ref
          .read(repositorioOcorrenciasProvider)
          .listar(filtro, limite: tamanhoPaginaOcorrencias, deslocamento: atual.itens.length);
      state = AsyncData(
        atual.copiar(
          itens: [...atual.itens, ...pagina.itens],
          total: pagina.total,
          carregandoMais: false,
        ),
      );
    } on Exception catch (erro) {
      state = AsyncData(atual.copiar(carregandoMais: false, erroAoCarregarMais: erro));
    }
  }
}
