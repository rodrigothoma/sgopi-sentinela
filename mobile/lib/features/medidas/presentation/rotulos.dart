import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/design/cores_sgopi.dart';
import '../../../core/apresentacao/mensagem_falha.dart';
import '../../../core/dominio/falha.dart';
import '../../../core/l10n/gerado/textos.dart';
import '../domain/medida.dart';

extension RotuloStatusMedida on StatusMedida {
  String rotulo(Textos t) => switch (this) {
    StatusMedida.ativa => t.medidaAtiva,
    StatusMedida.renovada => t.medidaRenovada,
    StatusMedida.revogada => t.medidaRevogada,
    StatusMedida.expirada => t.medidaExpirada,
  };

  Color cor(CoresSgopi c) => switch (this) {
    StatusMedida.ativa => c.sucesso,
    StatusMedida.renovada => c.informacao,
    StatusMedida.revogada => c.perigo,
    StatusMedida.expirada => c.neutro,
  };
}

extension RotuloTipoRestricao on TipoRestricao {
  String rotulo(Textos t) => switch (this) {
    TipoRestricao.afastamentoDoLar => t.restricaoAfastamentoLar,
    TipoRestricao.proibicaoDeContato => t.restricaoProibicaoContato,
    TipoRestricao.limiteDistanciaMetros => t.restricaoLimiteDistancia,
    TipoRestricao.suspensaoPorteArmas => t.restricaoSuspensaoArmas,
    TipoRestricao.outra => t.restricaoOutra,
  };
}

extension RotuloFiltroMedidas on FiltroMedidas {
  String rotulo(Textos t) => switch (this) {
    FiltroMedidas.vigentes => t.medidasVigentes,
    FiltroMedidas.revogadas => t.medidasRevogadas,
    FiltroMedidas.expiradas => t.medidasExpiradas,
    FiltroMedidas.todas => t.filtroTodas,
  };
}

String mensagemErroMedida(Textos t, ErroMedida erro) => switch (erro) {
  ErroMedida.semOcorrencia => t.erroMedidaSemOcorrencia,
  ErroMedida.semVitima => t.erroMedidaSemVitima,
  ErroMedida.semAgressor => t.erroMedidaSemAgressor,
  ErroMedida.vitimaIgualAgressor => t.erroVitimaIgualAgressor,
  ErroMedida.semRestricao => t.erroMedidaSemRestricao,
  ErroMedida.prazoInvalido => t.erroPrazoMedida(prazoMaximoDias),
  ErroMedida.distanciaInvalida => t.erroDistanciaMedida(
    distanciaMinimaPermitida,
    distanciaMaximaPermitida,
  ),
  ErroMedida.condicoesLongas => t.erroTextoLongo(tamanhoMaximoTextoMedida),
  ErroMedida.diasAdicionaisInvalidos => t.erroDiasAdicionais(prorrogacaoMaximaDias),
  ErroMedida.textoCurto => t.erroMotivoCurto(tamanhoMinimoMotivo),
  ErroMedida.textoLongo => t.erroTextoLongo(tamanhoMaximoTextoMedida),
};

String mensagemErroMedidas(Textos t, Object erro) => switch (erro) {
  Falha() => mensagemDeFalha(t, erro),
  MedidaInvalida(:final erros) => erros.map((e) => mensagemErroMedida(t, e)).join('\n'),
  _ => t.erroInesperado,
};
