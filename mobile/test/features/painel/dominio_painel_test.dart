import 'package:flutter_test/flutter_test.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/despacho.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';

import '../../fakes/exemplos.dart';

void main() {
  group('sinal de GPS (regra dos 60 s)', () {
    test('posição recente tem sinal; velha demais fica sem sinal', () {
      expect(viaturaDe(idadePosicao: const Duration(seconds: 60)).sinalEm(agora), SinalGps.ok);
      expect(
        viaturaDe(idadePosicao: const Duration(seconds: 61)).sinalEm(agora),
        SinalGps.semSinal,
      );
    });

    test('viatura que nunca mandou posição fica sem posição', () {
      expect(viaturaDe(posicao: null).sinalEm(agora), SinalGps.semPosicao);
    });
  });

  test('evento atualiza só os campos que trouxe', () {
    final v = viaturaDe();
    const nova = Coordenada(latitude: -29.79, longitude: -55.80);
    final movida = v.atualizada(posicao: nova, registradaEm: agora);
    expect(movida.posicao, nova);
    expect(movida.posicaoRegistradaEm, agora);
    expect(movida.situacao, v.situacao);
    expect(movida.prefixo, v.prefixo);
  });

  test('só Disponível e Indisponível alternam manualmente', () {
    expect(SituacaoViatura.disponivel.alternada, SituacaoViatura.indisponivel);
    expect(SituacaoViatura.indisponivel.alternada, SituacaoViatura.disponivel);
    expect(SituacaoViatura.emDeslocamento.alternaDisponibilidade, isFalse);
    expect(SituacaoViatura.operando.alternaDisponibilidade, isFalse);
  });

  test('códigos do backend viram enums e desconhecidos falham', () {
    expect(SituacaoViatura.deCodigo('EM_DESLOCAMENTO'), SituacaoViatura.emDeslocamento);
    expect(SinalGps.deCodigo('SEM_POSICAO'), SinalGps.semPosicao);
    expect(() => SituacaoViatura.deCodigo('VOANDO'), throwsFormatException);
  });

  test('desfecho é obrigatório e limitado a 4000 caracteres', () {
    expect(validarDesfecho('   '), ErroDespacho.desfechoVazio);
    expect(validarDesfecho('a' * 4001), ErroDespacho.desfechoLongo);
    expect(validarDesfecho('  Suspeito conduzido à delegacia.  '), isNull);
  });
}
