import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';
import 'package:sgopi_mobile/features/terminal/domain/terminal.dart';

import '../../fakes/exemplos.dart';

void main() {
  const pontoA = Coordenada(latitude: -29.7800, longitude: -55.7900);
  // ~15 m ao norte do pontoA
  const pontoB = Coordenada(latitude: -29.77986, longitude: -55.7900);
  // ~2 m ao norte do pontoA
  const pontoProximo = Coordenada(latitude: -29.77998, longitude: -55.7900);

  group('deveEnviarPosicao', () {
    test('sempre envia a primeira posição', () {
      expect(
        deveEnviarPosicao(ultimaEnviada: null, ultimoEnvioEm: null, atual: pontoA, agora: agora),
        isTrue,
      );
    });

    test('ignora antes de 5 s mesmo com deslocamento maior que 10 m', () {
      expect(
        deveEnviarPosicao(
          ultimaEnviada: pontoA,
          ultimoEnvioEm: agora,
          atual: pontoB,
          agora: agora.add(const Duration(seconds: 4)),
        ),
        isFalse,
      );
    });

    test('envia aos 5 s quando deslocou >= 10 m, mas segura se parado', () {
      expect(
        deveEnviarPosicao(
          ultimaEnviada: pontoA,
          ultimoEnvioEm: agora,
          atual: pontoB,
          agora: agora.add(const Duration(seconds: 5)),
        ),
        isTrue,
      );
      expect(
        deveEnviarPosicao(
          ultimaEnviada: pontoA,
          ultimoEnvioEm: agora,
          atual: pontoProximo,
          agora: agora.add(const Duration(seconds: 10)),
        ),
        isFalse,
      );
    });

    test('envia aos 20 s mesmo parado para nunca vencer a janela de 60 s', () {
      expect(
        deveEnviarPosicao(
          ultimaEnviada: pontoA,
          ultimoEnvioEm: agora,
          atual: pontoA,
          agora: agora.add(const Duration(seconds: 20)),
        ),
        isTrue,
      );
    });
  });

  group('detectarTransicaoSituacao', () {
    test('detecta despacho, chegada ao local e encerramento', () {
      expect(
        detectarTransicaoSituacao(SituacaoViatura.disponivel, SituacaoViatura.emDeslocamento),
        EventoSituacaoTerminal.despachada,
      );
      expect(
        detectarTransicaoSituacao(SituacaoViatura.emDeslocamento, SituacaoViatura.operando),
        EventoSituacaoTerminal.chegouAoLocal,
      );
      expect(
        detectarTransicaoSituacao(SituacaoViatura.operando, SituacaoViatura.disponivel),
        EventoSituacaoTerminal.atendimentoEncerrado,
      );
      expect(
        detectarTransicaoSituacao(SituacaoViatura.emDeslocamento, SituacaoViatura.emDeslocamento),
        isNull,
      );
    });
  });
}
