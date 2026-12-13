import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/core/dominio/falha.dart';
import 'package:sgopi_mobile/features/autenticacao/application/controlador_sessao.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/terminal/application/controlador_terminal.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import '../../fakes/container.dart';
import '../../fakes/exemplos.dart';

OrdemAtivaTerminal _ordem() => OrdemAtivaTerminal(
  ordemId: 'od-1',
  numeroOrdem: 'OD-2026-000001',
  ocorrenciaId: 'oc-1',
  numeroProtocolo: 'BO-2026-000123',
  natureza: 'Roubo',
  localizacao: 'Av. Brasil, 500',
  coordenada: const Coordenada(latitude: -29.7833, longitude: -55.7919),
  prioridade: PrioridadeOcorrencia.alta,
  apoio: false,
  criadaEm: agora,
);

void main() {
  test('ativarPara emite credencial, salva e encerra a sessão do operador', () async {
    final d = Dubles()..armazenamento.sessao = sessaoDe(Papel.operadorCentral);
    final container = d.container();
    await container.read(controladorSessaoProvider.future);
    await container.read(configuracaoTerminalProvider.future);

    await container.read(configuracaoTerminalProvider.notifier).ativarPara(viaturaDe());

    expect(d.armazenamentoTerminal.configuracao?.viaturaId, 'vt-1');
    expect(d.armazenamentoTerminal.configuracao?.credencial, 'cred-dispositivo-fake');
    expect(container.read(controladorSessaoProvider).value, isA<SemSessao>());
  });

  test('envio detecta despacho, dispara alerta, carrega destino e reage à chegada', () async {
    final d = Dubles()
      ..armazenamentoTerminal.configuracao = const ConfiguracaoTerminal(
        viaturaId: 'vt-1',
        prefixo: 'VTR-01',
        placa: 'IXZ-1A23',
        credencial: 'cred',
      )
      ..terminal.situacaoAtual = SituacaoViatura.emDeslocamento
      ..terminal.ordemAtiva = _ordem();
    final container = d.container();
    await container.read(configuracaoTerminalProvider.future);

    final ctrl = container.read(controladorTerminalProvider.notifier);
    ctrl.iniciarEnvio(tituloNotificacao: 'Terminal', textoNotificacao: 'Ativo');
    d.rastreamentoGps.emitir(const Coordenada(latitude: -29.7800, longitude: -55.7900));
    await Future<void>.delayed(Duration.zero);

    var estado = container.read(controladorTerminalProvider);
    expect(estado.situacao, SituacaoViatura.emDeslocamento);
    expect(estado.ultimoEvento, EventoSituacaoTerminal.despachada);
    expect(estado.ordemAtiva?.numeroProtocolo, 'BO-2026-000123');
    expect(d.alertaTerminal.alertas, 1);

    // Simula chegada automática ao local detectada pelo backend
    d.relogio.instante = d.relogio.instante.add(const Duration(seconds: 21));
    d.terminal.situacaoAtual = SituacaoViatura.operando;
    d.rastreamentoGps.emitir(const Coordenada(latitude: -29.7833, longitude: -55.7919));
    await Future<void>.delayed(Duration.zero);

    estado = container.read(controladorTerminalProvider);
    expect(estado.situacao, SituacaoViatura.operando);
    expect(estado.ultimoEvento, EventoSituacaoTerminal.chegouAoLocal);

    // Encerramento volta para DISPONIVEL e limpa ordem ativa
    d.relogio.instante = d.relogio.instante.add(const Duration(seconds: 21));
    d.terminal.situacaoAtual = SituacaoViatura.disponivel;
    d.rastreamentoGps.emitir(const Coordenada(latitude: -29.7833, longitude: -55.7919));
    await Future<void>.delayed(Duration.zero);

    estado = container.read(controladorTerminalProvider);
    expect(estado.situacao, SituacaoViatura.disponivel);
    expect(estado.ordemAtiva, isNull);
    expect(estado.ultimoEvento, EventoSituacaoTerminal.atendimentoEncerrado);
    ctrl.pararEnvio();
  });

  test('timestamp fora da janela sinaliza erro de relógio e descarta a leitura', () async {
    final d = Dubles()
      ..armazenamentoTerminal.configuracao = const ConfiguracaoTerminal(
        viaturaId: 'vt-1',
        prefixo: 'VTR-01',
        placa: 'IXZ-1A23',
        credencial: 'cred',
      )
      ..terminal.falhaNoEnvio = const Falha(
        TipoFalha.validacao,
        detalhe: 'Fora da janela',
        codigo: chaveTimestampForaJanela,
      );
    final container = d.container();
    await container.read(configuracaoTerminalProvider.future);

    final ctrl = container.read(controladorTerminalProvider.notifier);
    ctrl.iniciarEnvio(tituloNotificacao: 'Terminal', textoNotificacao: 'Ativo');
    d.rastreamentoGps.emitir(const Coordenada(latitude: -29.7800, longitude: -55.7900));
    await Future<void>.delayed(Duration.zero);

    expect(container.read(controladorTerminalProvider).erroRelogio, isTrue);
    expect(d.terminal.envios, isEmpty);
    ctrl.pararEnvio();
  });
}
