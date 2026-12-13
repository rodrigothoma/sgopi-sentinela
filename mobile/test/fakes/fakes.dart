import 'dart:async';
import 'dart:typed_data';

import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/core/dominio/pagina.dart';
import 'package:sgopi_mobile/core/dominio/relogio.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/portas.dart';
import 'package:sgopi_mobile/features/inqueritos/data/inquerito_mapper.dart';
import 'package:sgopi_mobile/features/inqueritos/domain/inquerito.dart';
import 'package:sgopi_mobile/features/inqueritos/domain/portas.dart';
import 'package:sgopi_mobile/features/medidas/data/medida_mapper.dart';
import 'package:sgopi_mobile/features/medidas/domain/medida.dart';
import 'package:sgopi_mobile/features/medidas/domain/portas.dart';
import 'package:sgopi_mobile/features/notificacoes/domain/notificacao.dart';
import 'package:sgopi_mobile/features/notificacoes/domain/portas.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/sessao.dart';
import 'package:sgopi_mobile/features/ocorrencias/data/ocorrencia_mapper.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/arquivo_evidencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/dados_ocorrencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/portas.dart';
import 'package:sgopi_mobile/features/painel/domain/despacho.dart';
import 'package:sgopi_mobile/features/painel/domain/portas.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/preferencias/domain/portas.dart';
import 'package:sgopi_mobile/features/preferencias/domain/preferencias.dart';
import 'package:sgopi_mobile/features/revisao/domain/decisao_revisao.dart';
import 'package:sgopi_mobile/features/revisao/domain/portas.dart';
import 'package:sgopi_mobile/features/tempo_real/domain/tempo_real.dart';
import 'package:sgopi_mobile/features/terminal/domain/portas.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import 'exemplos.dart';

/// Dentro de [RelogioFixo], `agora` é o próprio método; o instante de referência vem daqui.
final _instanteReferencia = agora;

final class RelogioFixo implements Relogio {
  RelogioFixo([DateTime? instante]) : instante = instante ?? _instanteReferencia;

  DateTime instante;

  @override
  DateTime agora() => instante;
}

final class ArmazenamentoSessaoMemoria implements ArmazenamentoSessao {
  ArmazenamentoSessaoMemoria([this.sessao]);

  Sessao? sessao;

  @override
  Future<Sessao?> carregar() async => sessao;

  @override
  Future<void> salvar(Sessao sessao) async => this.sessao = sessao;

  @override
  Future<void> limpar() async => sessao = null;
}

final class RepositorioAutenticacaoFake implements RepositorioAutenticacao {
  /// Login aceito -> sessão; ausente -> credenciais inválidas.
  final Map<String, Sessao> usuarios = {};

  @override
  Future<Sessao> entrar({required String login, required String senha}) async {
    final sessao = usuarios[login];
    if (sessao == null || senha != 'Senha@123') {
      throw const Falha(
        TipoFalha.naoAutenticado,
        detalhe: 'Credenciais inválidas.',
        codigo: 'auth.credenciais_invalidas',
        requestId: 'abcdef1234567890',
      );
    }
    return sessao;
  }
}

/// Repositório em memória com registro das chamadas, para casos de uso e telas.
final class RepositorioOcorrenciasFake implements RepositorioOcorrencias {
  RepositorioOcorrenciasFake({List<OcorrenciaDetalhe>? ocorrencias})
    : ocorrencias = {for (final o in ocorrencias ?? <OcorrenciaDetalhe>[]) o.id: o};

  final Map<String, OcorrenciaDetalhe> ocorrencias;
  final List<DadosOcorrencia> registradas = [];
  final List<(String, DadosOcorrencia)> correcoes = [];
  final List<(String, ArquivoEvidencia)> anexos = [];
  final List<(FiltroOcorrencias, int, int)> consultas = [];

  /// Nomes de arquivo que o "backend" recusa no upload.
  final Set<String> anexosRecusados = {};
  Falha? falhaNaListagem;

  /// Conteúdo devolvido no download; uma [Falha] aqui é lançada.
  Object conteudoEvidencia = pngMinimo;
  final List<(String, String)> downloads = [];

  @override
  Future<Pagina<OcorrenciaResumo>> listar(
    FiltroOcorrencias filtro, {
    required int limite,
    required int deslocamento,
  }) async {
    consultas.add((filtro, limite, deslocamento));
    if (falhaNaListagem case final falha?) throw falha;
    final todos = ocorrencias.values
        .where((o) => filtro.status.isEmpty || filtro.status.contains(o.status))
        .where((o) => _atendeBusca(o, filtro.busca))
        .toList();
    return Pagina(
      itens: todos.skip(deslocamento).take(limite).toList(),
      total: todos.length,
      limite: limite,
      deslocamento: deslocamento,
    );
  }

  /// Mesma semântica do backend: trechos sem diferenciar maiúsculas.
  static bool _atendeBusca(OcorrenciaDetalhe o, BuscaOcorrencias b) {
    bool contem(String campo, String? termo) =>
        termo == null || campo.toLowerCase().contains(termo.toLowerCase());
    return (b.texto == null || contem(o.descricao, b.texto) || contem(o.localizacao, b.texto)) &&
        contem(o.numeroProtocolo, b.protocolo) &&
        contem(o.natureza, b.natureza);
  }

  @override
  Future<OcorrenciaDetalhe> obter(String ocorrenciaId) async =>
      ocorrencias[ocorrenciaId] ?? (throw const Falha(TipoFalha.naoEncontrado));

  @override
  Future<ProtocoloRegistrado> registrar(DadosOcorrencia dados) async {
    registradas.add(dados);
    final id = 'oc-nova-${registradas.length}';
    ocorrencias[id] = OcorrenciaMapper.detalheDeJson(detalheJson(id: id));
    return ProtocoloRegistrado(
      ocorrenciaId: id,
      numeroProtocolo: 'BO-2026-000999',
      status: StatusOcorrencia.aguardandoRevisao,
      criadaEm: agora,
    );
  }

  @override
  Future<OcorrenciaDetalhe> corrigir(String ocorrenciaId, DadosOcorrencia dados) async {
    correcoes.add((ocorrenciaId, dados));
    return obter(ocorrenciaId);
  }

  @override
  Future<OcorrenciaDetalhe> reenviar(String ocorrenciaId) async {
    final json = detalheJson(id: ocorrenciaId, status: 'AGUARDANDO_REVISAO');
    return ocorrencias[ocorrenciaId] = OcorrenciaMapper.detalheDeJson(json);
  }

  @override
  Future<Evidencia> anexarEvidencia(String ocorrenciaId, ArquivoEvidencia arquivo) async {
    if (anexosRecusados.contains(arquivo.nome)) {
      throw const Falha(TipoFalha.validacao, codigo: 'evidencia.conteudo_invalido');
    }
    anexos.add((ocorrenciaId, arquivo));
    return Evidencia(
      id: 'ev-${anexos.length}',
      nomeOriginal: arquivo.nome,
      formato: 'jpeg',
      tamanhoBytes: arquivo.tamanhoBytes,
      hashSha256: 'a' * 64,
      enviadaEm: agora,
    );
  }

  @override
  Future<Uint8List> baixarEvidencia(String ocorrenciaId, String evidenciaId) async {
    downloads.add((ocorrenciaId, evidenciaId));
    return switch (conteudoEvidencia) {
      final Uint8List bytes => bytes,
      final Object erro => throw erro,
    };
  }
}

final class RepositorioRevisaoFake implements RepositorioRevisao {
  final List<(String, DecisaoRevisao)> decisoes = [];

  @override
  Future<OcorrenciaDetalhe> decidir(String ocorrenciaId, DecisaoRevisao decisao) async {
    decisoes.add((ocorrenciaId, decisao));
    final status = switch (decisao) {
      Validar() => 'VALIDADA',
      Devolver() => 'EM_CORRECAO',
      Rejeitar() => 'REJEITADA',
    };
    return OcorrenciaMapper.detalheDeJson(detalheJson(id: ocorrenciaId, status: status));
  }
}

final class LocalizacaoFake implements PortaLocalizacao {
  LocalizacaoFake([this.resultado = const Coordenada(latitude: -29.78, longitude: -55.79)]);

  Object resultado;

  @override
  Future<Coordenada> obterAtual() async => switch (resultado) {
    final Coordenada c => c,
    final Object erro => throw erro,
  };
}

final class SeletorImagemFake implements PortaSeletorImagem {
  ArquivoEvidencia? proxima;

  @override
  Future<ArquivoEvidencia?> selecionar(OrigemImagem origem) async => proxima;
}

final class ArmazenamentoPreferenciasMemoria implements ArmazenamentoPreferencias {
  ArmazenamentoPreferenciasMemoria([this.preferencias = const Preferencias()]);

  Preferencias preferencias;
  int gravacoes = 0;

  @override
  Preferencias carregar() => preferencias;

  @override
  Future<void> salvar(Preferencias preferencias) async {
    gravacoes++;
    this.preferencias = preferencias;
  }
}

/// Notificações em memória; [falhaAoMarcar] simula o backend recusando a marcação.
final class RepositorioNotificacoesFake implements RepositorioNotificacoes {
  final List<Notificacao> itens = [];
  final List<String> marcadas = [];
  final List<(int, int)> consultas = [];
  int marcarTodasChamadas = 0;
  Falha? falhaAoMarcar;

  @override
  Future<LoteNotificacoes> listar({required int limite, required int deslocamento}) async {
    consultas.add((limite, deslocamento));
    return LoteNotificacoes(
      itens: itens.skip(deslocamento).take(limite).toList(),
      naoLidas: await contarNaoLidas(),
    );
  }

  @override
  Future<int> contarNaoLidas() async => itens.where((n) => !n.lida).length;

  @override
  Future<void> marcarLida(String notificacaoId) async {
    if (falhaAoMarcar case final falha?) throw falha;
    marcadas.add(notificacaoId);
    final i = itens.indexWhere((n) => n.id == notificacaoId);
    if (i >= 0) itens[i] = itens[i].marcadaComoLida();
  }

  @override
  Future<void> marcarTodasLidas() async {
    marcarTodasChamadas++;
    for (var i = 0; i < itens.length; i++) {
      itens[i] = itens[i].marcadaComoLida();
    }
  }
}

/// Conexão de mentira: o teste injeta mensagens e derruba com o código que quiser.
final class CanalTempoRealFake implements CanalTempoReal {
  final _mensagens = StreamController<String>();
  final enviados = <String>[];
  bool fechado = false;

  @override
  int? codigoFechamento;

  @override
  Stream<String> get mensagens => _mensagens.stream;

  void receber(String texto) => _mensagens.add(texto);

  /// Simula o servidor fechando a conexão.
  void cair([int? codigo]) {
    codigoFechamento = codigo;
    unawaited(_mensagens.close());
  }

  @override
  void enviar(String texto) => enviados.add(texto);

  @override
  Future<void> fechar() async {
    fechado = true;
    if (!_mensagens.isClosed) await _mensagens.close();
  }
}

final class PortaTempoRealFake implements PortaTempoReal {
  final tokens = <String>[];
  final canais = <CanalTempoRealFake>[];

  /// Quantas das próximas tentativas devem falhar no handshake.
  int falhasPendentes = 0;

  /// O servidor recusa o token no handshake (HTTP 403).
  bool recusarToken = false;

  CanalTempoRealFake get atual => canais.last;

  @override
  Future<CanalTempoReal> abrir(String token) async {
    tokens.add(token);
    if (recusarToken) throw const SessaoRecusada();
    if (falhasPendentes > 0) {
      falhasPendentes--;
      throw StateError('servidor fora do ar');
    }
    final canal = CanalTempoRealFake();
    canais.add(canal);
    return canal;
  }
}

final class RepositorioFrotaFake implements RepositorioFrota {
  List<Viatura> viaturas = [];
  final alteracoes = <(String, SituacaoViatura)>[];
  int listagens = 0;
  Falha? falha;

  @override
  Future<List<Viatura>> listar() async {
    listagens++;
    if (falha case final f?) throw f;
    return [...viaturas];
  }

  @override
  Future<Viatura> alterarSituacao(String viaturaId, SituacaoViatura situacao) async {
    if (falha case final f?) throw f;
    alteracoes.add((viaturaId, situacao));
    final atualizada = viaturas.firstWhere((v) => v.id == viaturaId).atualizada(situacao: situacao);
    viaturas = [for (final v in viaturas) v.id == viaturaId ? atualizada : v];
    return atualizada;
  }
}

/// Despacho em memória: emite ordens numeradas e as encerra junto com a ocorrência.
final class RepositorioDespachoFake implements RepositorioDespacho {
  SugestoesDespacho sugestoesDaOcorrencia = const SugestoesDespacho(
    sugestoes: [],
    semElegiveis: false,
    disponiveisSemPosicao: [],
  );
  List<OrdemDespacho> ordens = [];
  final despachos = <(String, String, String?)>[];
  final encerramentos = <(String, String)>[];
  final consultasSugestoes = <String>[];
  Falha? falhaNoDespacho;

  @override
  Future<SugestoesDespacho> sugestoes(String ocorrenciaId) async {
    consultasSugestoes.add(ocorrenciaId);
    return sugestoesDaOcorrencia;
  }

  @override
  Future<OrdemDespacho> despachar({
    required String ocorrenciaId,
    required String viaturaId,
    String? observacoes,
  }) async {
    if (falhaNoDespacho case final f?) throw f;
    despachos.add((ocorrenciaId, viaturaId, observacoes));
    final ordem = OrdemDespacho(
      id: 'od-n${despachos.length}',
      numero: 'OD-2026-00010${despachos.length}',
      ocorrenciaId: ocorrenciaId,
      viaturaId: viaturaId,
      criadaEm: agora,
      ativa: true,
      apoio: ordens.any((o) => o.ocorrenciaId == ocorrenciaId),
      observacoes: observacoes,
    );
    ordens = [...ordens, ordem];
    return ordem;
  }

  @override
  Future<List<OrdemDespacho>> ordensAtivas() async => [...ordens];

  @override
  Future<void> encerrar(String ocorrenciaId, String desfecho) async {
    encerramentos.add((ocorrenciaId, desfecho));
    ordens = ordens.where((o) => o.ocorrenciaId != ocorrenciaId).toList();
  }
}

/// Inquéritos em memória guardados como JSON do backend, para reaproveitar o mapper.
final class RepositorioInqueritosFake implements RepositorioInqueritos {
  final Map<String, Map<String, dynamic>> inqueritos = {};
  final instaurados = <(String, List<String>)>[];
  final vinculos = <(String, List<String>)>[];
  final conclusoes = <(String, String)>[];
  Falha? falhaNoVinculo;

  void guardar(Map<String, dynamic> json) => inqueritos[json['id'] as String] = json;

  @override
  Future<Pagina<Inquerito>> listar(
    Set<StatusInquerito> status, {
    required int limite,
    required int deslocamento,
  }) async {
    final itens = inqueritos.values.map(InqueritoMapper.deJson).toList().reversed.toList();
    return Pagina(itens: itens, total: itens.length, limite: limite, deslocamento: deslocamento);
  }

  @override
  Future<Inquerito> obter(String inqueritoId) async => InqueritoMapper.deJson(
    inqueritos[inqueritoId] ?? (throw const Falha(TipoFalha.naoEncontrado)),
  );

  @override
  Future<Inquerito> instaurar(String ementa, List<String> ocorrenciasIds) async {
    instaurados.add((ementa, ocorrenciasIds));
    final json = inqueritoJson(
      id: 'iq-n${instaurados.length}',
      numero: 'IP-2026-00010${instaurados.length}',
      ementa: ementa,
      ocorrencias: ocorrenciasIds,
    );
    guardar(json);
    return InqueritoMapper.deJson(json);
  }

  @override
  Future<Inquerito> vincular(String inqueritoId, List<String> ocorrenciasIds) async {
    if (falhaNoVinculo case final f?) throw f;
    vinculos.add((inqueritoId, ocorrenciasIds));
    final atual = InqueritoMapper.deJson(inqueritos[inqueritoId]!);
    final json = inqueritoJson(
      id: atual.id,
      numero: atual.numero,
      ementa: atual.ementa,
      ocorrencias: [...atual.ocorrencias.map((o) => o.id), ...ocorrenciasIds],
    );
    guardar(json);
    return InqueritoMapper.deJson(json);
  }

  @override
  Future<Inquerito> concluir(String inqueritoId, String relatorioFinal) async {
    conclusoes.add((inqueritoId, relatorioFinal));
    final atual = InqueritoMapper.deJson(inqueritos[inqueritoId]!);
    final json = inqueritoJson(
      id: atual.id,
      numero: atual.numero,
      ementa: atual.ementa,
      status: 'CONCLUIDO',
      ocorrencias: [for (final o in atual.ocorrencias) o.id],
      relatorio: relatorioFinal,
    );
    guardar(json);
    return InqueritoMapper.deJson(json);
  }
}

final class RepositorioMedidasFake implements RepositorioMedidas {
  final Map<String, Map<String, dynamic>> medidas = {};
  final concessoes = <DadosConcessao>[];
  final renovacoes = <(String, int, String)>[];
  final revogacoes = <(String, String)>[];
  var listagens = 0;

  void guardar(Map<String, dynamic> json) => medidas[json['id'] as String] = json;

  @override
  Future<Pagina<MedidaProtetiva>> listar(
    Set<StatusMedida> status, {
    required int limite,
    required int deslocamento,
  }) async {
    listagens++;
    final itens = medidas.values.map(MedidaMapper.deJson).toList().reversed.toList();
    return Pagina(itens: itens, total: itens.length, limite: limite, deslocamento: deslocamento);
  }

  @override
  Future<MedidaProtetiva> conceder(DadosConcessao dados) async {
    concessoes.add(dados);
    final json = medidaJson(
      id: 'mp-n${concessoes.length}',
      numero: 'MPU-2026-00010${concessoes.length}',
      ocorrenciaId: dados.ocorrenciaId!,
      vitimaId: dados.vitimaId!,
      agressorId: dados.agressorId!,
      tipos: [for (final t in dados.tipos) t.codigo],
      distancia: dados.distanciaMinimaMetros,
      diasRestantes: dados.prazoDias!,
    );
    guardar(json);
    return MedidaMapper.deJson(json);
  }

  @override
  Future<MedidaProtetiva> renovar(String medidaId, int diasAdicionais, String justificativa) async {
    renovacoes.add((medidaId, diasAdicionais, justificativa));
    final json = {
      ...medidas[medidaId]!,
      'status': 'RENOVADA',
      'justificativa_renovacao': justificativa,
      'dias_restantes': (medidas[medidaId]!['dias_restantes'] as int) + diasAdicionais,
    };
    guardar(json);
    return MedidaMapper.deJson(json);
  }

  @override
  Future<MedidaProtetiva> revogar(String medidaId, String motivo) async {
    revogacoes.add((medidaId, motivo));
    final json = {...medidas[medidaId]!, 'status': 'REVOGADA', 'motivo_revogacao': motivo};
    guardar(json);
    return MedidaMapper.deJson(json);
  }
}

final class ArmazenamentoTerminalMemoria implements ArmazenamentoTerminal {
  ConfiguracaoTerminal? configuracao;

  @override
  Future<ConfiguracaoTerminal?> carregar() async => configuracao;

  @override
  Future<void> salvar(ConfiguracaoTerminal configuracao) async {
    this.configuracao = configuracao;
  }

  @override
  Future<void> limpar() async {
    configuracao = null;
  }
}

final class RepositorioTerminalFake implements RepositorioTerminal {
  String credencialEmitida = 'cred-dispositivo-fake';
  SituacaoViatura situacaoAtual = SituacaoViatura.disponivel;
  SinalGps sinalAtual = SinalGps.ok;
  OrdemAtivaTerminal? ordemAtiva;
  Falha? falhaNoEnvio;
  final List<(ConfiguracaoTerminal, Coordenada, DateTime)> envios = [];
  int consultasOrdemAtiva = 0;

  @override
  Future<String> emitirCredencial(String viaturaId) async => credencialEmitida;

  @override
  Future<Viatura> enviarPosicao({
    required ConfiguracaoTerminal configuracao,
    required Coordenada coordenada,
    required DateTime registradaEm,
  }) async {
    if (falhaNoEnvio case final f?) throw f;
    envios.add((configuracao, coordenada, registradaEm));
    return Viatura(
      id: configuracao.viaturaId,
      prefixo: configuracao.prefixo,
      placa: configuracao.placa,
      situacao: situacaoAtual,
      posicao: coordenada,
      posicaoRegistradaEm: registradaEm,
      sinal: sinalAtual,
      versao: envios.length,
    );
  }

  @override
  Future<OrdemAtivaTerminal?> obterOrdemAtiva(ConfiguracaoTerminal configuracao) async {
    consultasOrdemAtiva++;
    return ordemAtiva;
  }
}

final class RastreamentoGpsFake implements PortaRastreamentoGps {
  StreamController<Coordenada>? _controlador;
  LocalizacaoIndisponivel? erro;

  void emitir(Coordenada coordenada) => _controlador?.add(coordenada);

  void emitirErro(Object erro) => _controlador?.addError(erro);

  @override
  Stream<Coordenada> acompanhar({
    required String tituloNotificacao,
    required String textoNotificacao,
  }) {
    if (erro case final e?) return Stream.error(e);
    _controlador = StreamController<Coordenada>.broadcast();
    return _controlador!.stream;
  }
}

final class AlertaTerminalFake implements PortaAlertaTerminal {
  int alertas = 0;

  @override
  Future<void> alertarDespacho() async {
    alertas++;
  }
}

final class SeletorDocumentoFake implements PortaSeletorDocumento {
  ArquivoEvidencia? proximo;

  @override
  Future<ArquivoEvidencia?> selecionarPdf() async => proximo;
}

final class AbridorArquivoFake implements PortaAbridorArquivo {
  final List<(String nome, String mime, int tamanho)> abertos = [];
  Exception? falha;

  @override
  Future<void> abrir(
    Uint8List bytes, {
    required String nomeArquivo,
    required String tipoMime,
  }) async {
    if (falha case final e?) throw e;
    abertos.add((nomeArquivo, tipoMime, bytes.length));
  }
}
