import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/design/cores_sgopi.dart';
import '../../../core/l10n/gerado/textos.dart';
import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/presentation/rotulos.dart';
import '../../tempo_real/domain/tempo_real.dart';
import '../domain/despacho.dart';
import '../domain/viatura.dart';

extension RotuloSituacaoViatura on SituacaoViatura {
  String rotulo(Textos t) => switch (this) {
    SituacaoViatura.disponivel => t.situacaoDisponivel,
    SituacaoViatura.emDeslocamento => t.situacaoEmDeslocamento,
    SituacaoViatura.operando => t.situacaoOperando,
    SituacaoViatura.indisponivel => t.situacaoIndisponivel,
  };

  /// Cores do marcador no `MapaTatico.tsx` do web.
  Color cor(CoresSgopi c) => switch (this) {
    SituacaoViatura.disponivel => c.sucesso,
    SituacaoViatura.emDeslocamento => c.informacao,
    SituacaoViatura.operando => c.operando,
    SituacaoViatura.indisponivel => c.neutro,
  };
}

extension RotuloSinalGps on SinalGps {
  String rotulo(Textos t) => switch (this) {
    SinalGps.ok => t.sinalOk,
    SinalGps.semSinal => t.sinalSemSinal,
    SinalGps.semPosicao => t.sinalSemPosicao,
  };
}

extension CorViaturaNoMapa on Viatura {
  /// Sem sinal o web pinta a viatura de âmbar, qualquer que seja a situação:
  /// a posição exibida pode estar desatualizada.
  Color cor(CoresSgopi c) => sinal == SinalGps.ok ? situacao.cor(c) : c.aviso;
}

/// No mapa do web: vermelho aguardando despacho, laranja em atendimento.
Color corOcorrenciaNoMapa(StatusOcorrencia status, CoresSgopi c) =>
    status == StatusOcorrencia.validada ? c.perigo : c.alta;

String rotuloConexao(Textos t, EstadoConexao estado) => switch (estado) {
  EstadoConexao.conectando => t.conexaoConectando,
  EstadoConexao.conectado => t.conexaoAoVivo,
  EstadoConexao.reconectando => t.conexaoReconectando,
  EstadoConexao.desconectado => t.conexaoDesconectada,
};

Color corConexao(CoresSgopi c, EstadoConexao estado) => switch (estado) {
  EstadoConexao.conectado => c.sucesso,
  EstadoConexao.conectando || EstadoConexao.reconectando => c.aviso,
  EstadoConexao.desconectado => c.perigo,
};

/// "1,23 km" no formato do idioma ativo.
String distanciaKm(Textos t, double km) =>
    t.sugestaoDistancia(NumberFormat('0.00', t.localeName).format(km));

/// Mensagem para qualquer erro lançado pelos fluxos do painel.
String mensagemErroPainel(Textos t, Object erro) => switch (erro) {
  DespachoInvalido(:final erro) => switch (erro) {
    ErroDespacho.observacoesLongas => t.erroObservacoesLongas(tamanhoMaximoObservacoes),
    ErroDespacho.desfechoVazio => t.erroDesfechoVazio,
    ErroDespacho.desfechoLongo => t.erroDesfechoLongo(tamanhoMaximoDesfecho),
    ErroDespacho.situacaoNaoAlternavel => t.erroSituacaoNaoAlternavel,
  },
  _ => mensagemDeErro(t, erro),
};
