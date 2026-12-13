import 'dart:async';

import 'package:riverpod/riverpod.dart';

import '../../../core/aplicacao/dependencias.dart';
import '../../../core/dominio/falha.dart';
import '../../autenticacao/application/controlador_sessao.dart';
import '../../ocorrencias/domain/ocorrencia.dart';
import '../../ocorrencias/domain/portas.dart';
import '../../painel/domain/viatura.dart';
import '../domain/terminal.dart';
import 'dependencias.dart';

/// Configuração persistida do modo terminal. Quando não é `null`, o app abre
/// diretamente em `/terminal` sem exigir sessão de usuário.
final configuracaoTerminalProvider =
    AsyncNotifierProvider<ControladorConfiguracaoTerminal, ConfiguracaoTerminal?>(
      ControladorConfiguracaoTerminal.new,
    );

class ControladorConfiguracaoTerminal extends AsyncNotifier<ConfiguracaoTerminal?> {
  @override
  Future<ConfiguracaoTerminal?> build() => ref.read(armazenamentoTerminalProvider).carregar();

  /// Emite credencial com a sessão do Operador/Supervisor, grava e sai da sessão.
  Future<void> ativarPara(Viatura viatura) async {
    final configuracao = await ref.read(configurarTerminalProvider).executar(viatura);
    await ref.read(controladorSessaoProvider.notifier).sair();
    state = AsyncData(configuracao);
  }

  /// Remove a credencial do aparelho e devolve o app ao fluxo normal de login.
  Future<void> desativar() async {
    ref.read(controladorTerminalProvider.notifier).pararEnvio();
    await ref.read(armazenamentoTerminalProvider).limpar();
    state = const AsyncData(null);
  }
}

/// Estado operacional da tela do terminal embarcado.
final class EstadoTerminal {
  const EstadoTerminal({
    this.enviando = false,
    this.situacao,
    this.sinal = SinalGps.semPosicao,
    this.ultimaPosicao,
    this.ultimoEnvioEm,
    this.ordemAtiva,
    this.erroRelogio = false,
    this.erroCredencial = false,
    this.erroLocalizacao,
    this.ultimoErroEnvio,
    this.ultimoEvento,
    this.contadorEventos = 0,
  });

  final bool enviando;
  final SituacaoViatura? situacao;
  final SinalGps sinal;
  final Coordenada? ultimaPosicao;
  final DateTime? ultimoEnvioEm;
  final OrdemAtivaTerminal? ordemAtiva;
  final bool erroRelogio;
  final bool erroCredencial;
  final MotivoLocalizacaoIndisponivel? erroLocalizacao;
  final Falha? ultimoErroEnvio;
  final EventoSituacaoTerminal? ultimoEvento;
  final int contadorEventos;

  static const _naoAlterado = Object();

  EstadoTerminal copiar({
    bool? enviando,
    SituacaoViatura? situacao,
    SinalGps? sinal,
    Coordenada? ultimaPosicao,
    DateTime? ultimoEnvioEm,
    Object? ordemAtiva = _naoAlterado,
    bool? erroRelogio,
    bool? erroCredencial,
    Object? erroLocalizacao = _naoAlterado,
    Object? ultimoErroEnvio = _naoAlterado,
    Object? ultimoEvento = _naoAlterado,
    int? contadorEventos,
  }) => EstadoTerminal(
    enviando: enviando ?? this.enviando,
    situacao: situacao ?? this.situacao,
    sinal: sinal ?? this.sinal,
    ultimaPosicao: ultimaPosicao ?? this.ultimaPosicao,
    ultimoEnvioEm: ultimoEnvioEm ?? this.ultimoEnvioEm,
    ordemAtiva: identical(ordemAtiva, _naoAlterado)
        ? this.ordemAtiva
        : ordemAtiva as OrdemAtivaTerminal?,
    erroRelogio: erroRelogio ?? this.erroRelogio,
    erroCredencial: erroCredencial ?? this.erroCredencial,
    erroLocalizacao: identical(erroLocalizacao, _naoAlterado)
        ? this.erroLocalizacao
        : erroLocalizacao as MotivoLocalizacaoIndisponivel?,
    ultimoErroEnvio: identical(ultimoErroEnvio, _naoAlterado)
        ? this.ultimoErroEnvio
        : ultimoErroEnvio as Falha?,
    ultimoEvento: identical(ultimoEvento, _naoAlterado)
        ? this.ultimoEvento
        : ultimoEvento as EventoSituacaoTerminal?,
    contadorEventos: contadorEventos ?? this.contadorEventos,
  );
}

final controladorTerminalProvider = NotifierProvider<ControladorTerminal, EstadoTerminal>(
  ControladorTerminal.new,
);

/// Controla a transmissão periódica de GPS, detecção de despacho/chegada e busca do destino.
class ControladorTerminal extends Notifier<EstadoTerminal> {
  StreamSubscription<Coordenada>? _gps;
  Timer? _heartbeat;
  Coordenada? _ultimaLida;
  Coordenada? _ultimaEnviada;
  DateTime? _ultimoEnvioEm;
  bool _envioEmAndamento = false;

  @override
  EstadoTerminal build() {
    ref.onDispose(_encerrarAssinaturas);
    return const EstadoTerminal();
  }

  void iniciarEnvio({required String tituloNotificacao, required String textoNotificacao}) {
    if (state.enviando) return;
    final configuracao = ref.read(configuracaoTerminalProvider).value;
    if (configuracao == null) return;
    _encerrarAssinaturas();
    state = state.copiar(
      enviando: true,
      erroLocalizacao: null,
      erroCredencial: false,
      ultimoErroEnvio: null,
    );
    final fluxo = ref
        .read(portaRastreamentoGpsProvider)
        .acompanhar(tituloNotificacao: tituloNotificacao, textoNotificacao: textoNotificacao);
    _gps = fluxo.listen(_aoReceberCoordenada, onError: _aoErroGps, onDone: pararEnvio);
    _heartbeat = Timer.periodic(
      ref.read(intervaloHeartbeatTerminalProvider),
      (_) => _tentarHeartbeat(),
    );
  }

  void pararEnvio() {
    _encerrarAssinaturas();
    if (state.enviando) state = state.copiar(enviando: false);
  }

  void _encerrarAssinaturas() {
    unawaited(_gps?.cancel());
    _gps = null;
    _heartbeat?.cancel();
    _heartbeat = null;
  }

  void _aoReceberCoordenada(Coordenada coordenada) {
    _ultimaLida = coordenada;
    final agora = ref.read(relogioProvider).agora();
    if (!deveEnviarPosicao(
      ultimaEnviada: _ultimaEnviada,
      ultimoEnvioEm: _ultimoEnvioEm,
      atual: coordenada,
      agora: agora,
    )) {
      return;
    }
    unawaited(_enviar(coordenada, agora));
  }

  void _tentarHeartbeat() {
    final ultima = _ultimaLida;
    if (ultima == null || !state.enviando) return;
    final agora = ref.read(relogioProvider).agora();
    if (deveEnviarPosicao(
      ultimaEnviada: _ultimaEnviada,
      ultimoEnvioEm: _ultimoEnvioEm,
      atual: ultima,
      agora: agora,
    )) {
      unawaited(_enviar(ultima, agora));
    }
  }

  void _aoErroGps(Object erro) {
    final motivo = erro is LocalizacaoIndisponivel
        ? erro.motivo
        : MotivoLocalizacaoIndisponivel.falhaLeitura;
    _encerrarAssinaturas();
    state = state.copiar(enviando: false, erroLocalizacao: motivo);
  }

  Future<void> _enviar(Coordenada coordenada, DateTime agora) async {
    if (_envioEmAndamento) return;
    final configuracao = ref.read(configuracaoTerminalProvider).value;
    if (configuracao == null) return;
    _envioEmAndamento = true;
    try {
      final viatura = await ref
          .read(repositorioTerminalProvider)
          .enviarPosicao(configuracao: configuracao, coordenada: coordenada, registradaEm: agora);
      _ultimaEnviada = coordenada;
      _ultimoEnvioEm = agora;
      await _processarResposta(configuracao, viatura, coordenada, agora);
    } on Falha catch (falha) {
      // Posições que falham são descartadas (sem fila offline: janela estrita de ±60 s).
      if (falha.codigo == chaveTimestampForaJanela) {
        state = state.copiar(erroRelogio: true, ultimoErroEnvio: falha);
      } else if (falha.tipo == TipoFalha.naoAutenticado) {
        _encerrarAssinaturas();
        state = state.copiar(enviando: false, erroCredencial: true, ultimoErroEnvio: falha);
      } else {
        state = state.copiar(ultimoErroEnvio: falha);
      }
    } on Exception {
      // Falha inesperada descarta apenas esta leitura; o próximo ciclo tenta novamente.
    } finally {
      _envioEmAndamento = false;
    }
  }

  Future<void> _processarResposta(
    ConfiguracaoTerminal configuracao,
    Viatura viatura,
    Coordenada coordenada,
    DateTime agora,
  ) async {
    final anterior = state.situacao;
    final evento = detectarTransicaoSituacao(anterior, viatura.situacao);
    final novoContador = evento == null ? state.contadorEventos : state.contadorEventos + 1;
    final limparOrdem =
        viatura.situacao == SituacaoViatura.disponivel ||
        viatura.situacao == SituacaoViatura.indisponivel;

    state = state.copiar(
      situacao: viatura.situacao,
      sinal: viatura.sinal,
      ultimaPosicao: coordenada,
      ultimoEnvioEm: agora,
      erroRelogio: false,
      erroCredencial: false,
      ultimoErroEnvio: null,
      ordemAtiva: limparOrdem ? null : state.ordemAtiva,
      ultimoEvento: evento ?? state.ultimoEvento,
      contadorEventos: novoContador,
    );

    if (evento == EventoSituacaoTerminal.despachada) {
      unawaited(ref.read(portaAlertaTerminalProvider).alertarDespacho());
    }
    final precisaBuscarOrdem =
        (viatura.situacao == SituacaoViatura.emDeslocamento ||
            viatura.situacao == SituacaoViatura.operando) &&
        (evento == EventoSituacaoTerminal.despachada || state.ordemAtiva == null);
    if (precisaBuscarOrdem) {
      await _carregarOrdemAtiva(configuracao);
    }
  }

  Future<void> _carregarOrdemAtiva(ConfiguracaoTerminal configuracao) async {
    try {
      final ordem = await ref.read(repositorioTerminalProvider).obterOrdemAtiva(configuracao);
      state = state.copiar(ordemAtiva: ordem);
    } on Exception {
      // Mantém o estado do despacho mesmo que a leitura complementar do destino falhe.
    }
  }
}
