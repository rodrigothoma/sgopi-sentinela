import 'dart:async';

import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../ocorrencias/application/dependencias.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../tempo_real/application/conexao_tempo_real.dart';
import '../../tempo_real/domain/tempo_real.dart';
import '../domain/despacho.dart';
import '../domain/viatura.dart';
import 'dependencias.dart';

/// Ocorrências que interessam à Central: aguardando despacho ou já em atendimento,
/// as mais graves primeiro (mesma consulta do `PainelTaticoPage.tsx`).
const filtroPainel = FiltroOcorrencias(
  status: {StatusOcorrencia.validada, StatusOcorrencia.emAtendimento},
  ordenarPorPrioridade: true,
);
const limiteOcorrenciasPainel = 200;

/// De quanto em quanto tempo o sinal das viaturas é reavaliado (regra dos 60 s).
final intervaloSinalProvider = Provider<Duration>((ref) => const Duration(seconds: 5));

/// Viatura chegou a menos de 50 m da ocorrência (o backend detecta pelo GPS).
final class AvisoChegada {
  const AvisoChegada({required this.prefixo, required this.protocolo, required this.numeroOrdem});

  final String prefixo;
  final String protocolo;
  final String numeroOrdem;
}

final class EstadoPainel {
  const EstadoPainel({
    required this.viaturas,
    required this.ocorrencias,
    required this.ordensAtivas,
    this.ultimaChegada,
  });

  final List<Viatura> viaturas;
  final List<OcorrenciaResumo> ocorrencias;
  final List<OrdemDespacho> ordensAtivas;

  /// Objeto novo a cada chegada: a tela escuta a troca e mostra o aviso.
  final AvisoChegada? ultimaChegada;

  int get emAtendimento =>
      ocorrencias.where((o) => o.status == StatusOcorrencia.emAtendimento).length;

  List<Viatura> get semSinal => viaturas.where((v) => v.sinal != SinalGps.ok).toList();

  Viatura? viatura(String id) => viaturas.where((v) => v.id == id).firstOrNull;

  OcorrenciaResumo? ocorrencia(String id) => ocorrencias.where((o) => o.id == id).firstOrNull;

  List<OrdemDespacho> ordensDa(String ocorrenciaId) =>
      ordensAtivas.where((o) => o.ocorrenciaId == ocorrenciaId).toList();

  /// Ordem ativa da viatura (no máximo uma, garantido pelo banco).
  OrdemDespacho? ordemDaViatura(String viaturaId) =>
      ordensAtivas.where((o) => o.viaturaId == viaturaId).firstOrNull;

  EstadoPainel copiar({
    List<Viatura>? viaturas,
    List<OcorrenciaResumo>? ocorrencias,
    List<OrdemDespacho>? ordensAtivas,
    AvisoChegada? ultimaChegada,
  }) => EstadoPainel(
    viaturas: viaturas ?? this.viaturas,
    ocorrencias: ocorrencias ?? this.ocorrencias,
    ordensAtivas: ordensAtivas ?? this.ordensAtivas,
    ultimaChegada: ultimaChegada ?? this.ultimaChegada,
  );
}

final painelProvider = AsyncNotifierProvider<ControladorPainel, EstadoPainel>(
  ControladorPainel.new,
  isAutoDispose: true,
);

/// Estado do Painel Tático: carga inicial por REST e, depois, atualização pelo tempo real
/// (posições, situações, despachos e encerramentos feitos por qualquer central).
class ControladorPainel extends AsyncNotifier<EstadoPainel> {
  @override
  Future<EstadoPainel> build() async {
    final conexao = ref.watch(conexaoTempoRealProvider);
    final eventos = conexao.eventos.listen(_aoEvento);
    final reconexoes = conexao.reconexoes.listen((_) => unawaited(_recarregar()));
    final sinal = Timer.periodic(ref.watch(intervaloSinalProvider), (_) => _reavaliarSinal());
    ref.onDispose(() {
      unawaited(eventos.cancel());
      unawaited(reconexoes.cancel());
      sinal.cancel();
    });
    final (viaturas, ocorrencias, ordens) = await (
      _buscarViaturas(),
      _buscarOcorrencias(),
      _buscarOrdens(),
    ).wait;
    return EstadoPainel(viaturas: viaturas, ocorrencias: ocorrencias, ordensAtivas: ordens);
  }

  /// Lança `Falha` ou [DespachoInvalido]; em caso de sucesso o painel já está atualizado.
  Future<OrdemDespacho> despachar({
    required String ocorrenciaId,
    required String viaturaId,
    String? observacoes,
  }) async {
    final ordem = await ref
        .read(despacharViaturaProvider)
        .executar(ocorrenciaId: ocorrenciaId, viaturaId: viaturaId, observacoes: observacoes);
    await _recarregar();
    return ordem;
  }

  Future<void> encerrar(String ocorrenciaId, String desfecho) async {
    await ref.read(encerrarAtendimentoProvider).executar(ocorrenciaId, desfecho);
    await _recarregar();
  }

  Future<void> alterarDisponibilidade(Viatura viatura) async {
    final atualizada = await ref.read(alterarDisponibilidadeProvider).executar(viatura);
    _mudar((e) => e.copiar(viaturas: _substituir(e.viaturas, atualizada)));
  }

  Future<List<Viatura>> _buscarViaturas() async {
    final viaturas = await ref.read(repositorioFrotaProvider).listar();
    final agora = ref.read(relogioProvider).agora();
    return [for (final v in viaturas) v.atualizada(sinal: v.sinalEm(agora))];
  }

  Future<List<OcorrenciaResumo>> _buscarOcorrencias() async =>
      (await ref
              .read(repositorioOcorrenciasProvider)
              .listar(filtroPainel, limite: limiteOcorrenciasPainel, deslocamento: 0))
          .itens;

  Future<List<OrdemDespacho>> _buscarOrdens() =>
      ref.read(repositorioDespachoProvider).ordensAtivas();

  /// Recarga depois de uma ação ou de uma reconexão. Falha de rede aqui não derruba
  /// o painel: ele continua com o que tinha e o próximo evento ou reconexão corrige.
  Future<void> _recarregar() async {
    try {
      final (viaturas, ocorrencias, ordens) = await (
        _buscarViaturas(),
        _buscarOcorrencias(),
        _buscarOrdens(),
      ).wait;
      _mudar((e) => e.copiar(viaturas: viaturas, ocorrencias: ocorrencias, ordensAtivas: ordens));
    } on Object {
      return;
    }
  }

  Future<void> _recarregarParte(
    Future<EstadoPainel Function(EstadoPainel)> Function() buscar,
  ) async {
    try {
      final aplicar = await buscar();
      _mudar(aplicar);
    } on Object {
      return;
    }
  }

  void _aoEvento(EventoTempoReal evento) {
    try {
      _aplicar(evento);
    } on FormatException {
      return; // evento com código que o app não conhece: ignora em vez de derrubar o painel
    }
  }

  void _aplicar(EventoTempoReal evento) {
    final dados = evento.dados;
    switch (evento.tipo) {
      case 'PosicaoAtualizada' || 'ViaturaSituacaoAlterada':
        _atualizarViatura(dados);
      case 'ViaturaChegouAoLocal':
        _atualizarViatura(dados);
        _avisarChegada(dados);
      case 'ViaturaCadastroAlterado':
        unawaited(
          _recarregarParte(() async {
            final viaturas = await _buscarViaturas();
            return (EstadoPainel e) => e.copiar(viaturas: viaturas);
          }),
        );
      case 'ViaturaExcluida':
        final id = dados['viatura_id'];
        _mudar((e) => e.copiar(viaturas: e.viaturas.where((v) => v.id != id).toList()));
      case 'OcorrenciaValidada' ||
          'OcorrenciaDespachada' ||
          'OrdemDeDespachoCriada' ||
          'OcorrenciaEncerrada' ||
          'OcorrenciaArquivada' ||
          'OcorrenciaExcluida' ||
          'OcorrenciaPrioridadeAlterada':
        unawaited(
          _recarregarParte(() async {
            final (ocorrencias, ordens) = await (_buscarOcorrencias(), _buscarOrdens()).wait;
            return (EstadoPainel e) => e.copiar(ocorrencias: ocorrencias, ordensAtivas: ordens);
          }),
        );
    }
  }

  void _atualizarViatura(Map<String, Object?> dados) {
    final id = dados['viatura_id'];
    final situacao = dados['situacao'];
    final latitude = dados['latitude'];
    final longitude = dados['longitude'];
    final registradaEm = dados['registrada_em'];
    final posicao = latitude is num && longitude is num
        ? Coordenada(latitude: latitude.toDouble(), longitude: longitude.toDouble())
        : null;
    final instante = registradaEm is String ? DateTime.tryParse(registradaEm) : null;
    final agora = ref.read(relogioProvider).agora();
    _mudar(
      (e) => e.copiar(
        viaturas: [
          for (final v in e.viaturas)
            if (v.id == id)
              _comSinal(
                v.atualizada(
                  situacao: situacao is String ? SituacaoViatura.deCodigo(situacao) : null,
                  posicao: posicao,
                  registradaEm: instante,
                ),
                agora,
              )
            else
              v,
        ],
      ),
    );
  }

  void _avisarChegada(Map<String, Object?> dados) {
    final aviso = AvisoChegada(
      prefixo: '${dados['prefixo'] ?? ''}',
      protocolo: '${dados['numero_protocolo'] ?? ''}',
      numeroOrdem: '${dados['numero_ordem'] ?? ''}',
    );
    _mudar((e) => e.copiar(ultimaChegada: aviso));
  }

  void _reavaliarSinal() {
    final atual = state.value;
    if (atual == null) return;
    final agora = ref.read(relogioProvider).agora();
    if (atual.viaturas.every((v) => v.sinalEm(agora) == v.sinal)) return;
    _mudar((e) => e.copiar(viaturas: [for (final v in e.viaturas) _comSinal(v, agora)]));
  }

  Viatura _comSinal(Viatura v, DateTime agora) => v.atualizada(sinal: v.sinalEm(agora));

  void _mudar(EstadoPainel Function(EstadoPainel) alteracao) {
    final atual = state.value;
    if (atual != null) state = AsyncData(alteracao(atual));
  }

  static List<Viatura> _substituir(List<Viatura> viaturas, Viatura nova) => [
    for (final v in viaturas) v.id == nova.id ? nova : v,
  ];
}
