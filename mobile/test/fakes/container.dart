import 'package:riverpod/misc.dart' show Override;
import 'package:riverpod/riverpod.dart';
import 'package:sgopi_mobile/core/aplicacao/dependencias.dart';
import 'package:sgopi_mobile/core/apresentacao/componentes/mapa_sgopi.dart';
import 'package:sgopi_mobile/features/autenticacao/application/dependencias.dart';
import 'package:sgopi_mobile/features/inqueritos/application/dependencias.dart';
import 'package:sgopi_mobile/features/medidas/application/dependencias.dart';
import 'package:sgopi_mobile/features/notificacoes/application/notificacoes.dart';
import 'package:sgopi_mobile/features/ocorrencias/application/dependencias.dart';
import 'package:sgopi_mobile/features/painel/application/dependencias.dart';
import 'package:sgopi_mobile/features/preferencias/application/preferencias.dart';
import 'package:sgopi_mobile/features/revisao/application/dependencias.dart';
import 'package:sgopi_mobile/features/tempo_real/application/conexao_tempo_real.dart';
import 'package:sgopi_mobile/features/terminal/application/dependencias.dart';

import 'fakes.dart';

/// Conjunto de fakes ligado às portas, no papel de `app/di.dart` nos testes.
final class Dubles {
  final relogio = RelogioFixo();
  final armazenamento = ArmazenamentoSessaoMemoria();
  final autenticacao = RepositorioAutenticacaoFake();
  final ocorrencias = RepositorioOcorrenciasFake();
  final revisao = RepositorioRevisaoFake();
  final localizacao = LocalizacaoFake();
  final seletor = SeletorImagemFake();
  final seletorDocumento = SeletorDocumentoFake();
  final abridorArquivo = AbridorArquivoFake();
  final preferencias = ArmazenamentoPreferenciasMemoria();
  final notificacoes = RepositorioNotificacoesFake();
  final tempoReal = PortaTempoRealFake();
  final frota = RepositorioFrotaFake();
  final despacho = RepositorioDespachoFake();
  final inqueritos = RepositorioInqueritosFake();
  final medidas = RepositorioMedidasFake();
  final armazenamentoTerminal = ArmazenamentoTerminalMemoria();
  final terminal = RepositorioTerminalFake();
  final rastreamentoGps = RastreamentoGpsFake();
  final alertaTerminal = AlertaTerminalFake();
  String idiomaDoAparelho = 'pt';

  List<Override> get substituicoes => [
    relogioProvider.overrideWithValue(relogio),
    armazenamentoSessaoProvider.overrideWithValue(armazenamento),
    repositorioAutenticacaoProvider.overrideWithValue(autenticacao),
    repositorioOcorrenciasProvider.overrideWithValue(ocorrencias),
    repositorioRevisaoProvider.overrideWithValue(revisao),
    portaLocalizacaoProvider.overrideWithValue(localizacao),
    portaSeletorImagemProvider.overrideWithValue(seletor),
    portaSeletorDocumentoProvider.overrideWithValue(seletorDocumento),
    portaAbridorArquivoProvider.overrideWithValue(abridorArquivo),
    armazenamentoPreferenciasProvider.overrideWithValue(preferencias),
    idiomaDoAparelhoProvider.overrideWithValue(idiomaDoAparelho),
    repositorioNotificacoesProvider.overrideWithValue(notificacoes),
    portaTempoRealProvider.overrideWithValue(tempoReal),
    repositorioFrotaProvider.overrideWithValue(frota),
    repositorioDespachoProvider.overrideWithValue(despacho),
    repositorioInqueritosProvider.overrideWithValue(inqueritos),
    repositorioMedidasProvider.overrideWithValue(medidas),
    armazenamentoTerminalProvider.overrideWithValue(armazenamentoTerminal),
    repositorioTerminalProvider.overrideWithValue(terminal),
    portaRastreamentoGpsProvider.overrideWithValue(rastreamentoGps),
    portaAlertaTerminalProvider.overrideWithValue(alertaTerminal),
    versaoAppProvider.overrideWithValue('1.0.0+1'),
    provedorTilesProvider.overrideWithValue(null),
  ];

  ProviderContainer container() =>
      ProviderContainer.test(overrides: substituicoes, retry: (_, _) => null);
}
