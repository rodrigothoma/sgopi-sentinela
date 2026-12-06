import 'package:material_ui/material_ui.dart';

import '../../../core/apresentacao/design/cores_sgopi.dart';
import '../../../core/apresentacao/mensagem_falha.dart';
import '../../../core/dominio/falha.dart';
import '../../../core/l10n/gerado/textos.dart';
import '../domain/inquerito.dart';

extension RotuloStatusInquerito on StatusInquerito {
  String rotulo(Textos t) => switch (this) {
    StatusInquerito.emAndamento => t.inqueritoEmAndamento,
    StatusInquerito.concluido => t.inqueritoConcluido,
    StatusInquerito.arquivado => t.inqueritoArquivado,
  };

  Color cor(CoresSgopi c) => switch (this) {
    StatusInquerito.emAndamento => c.informacao,
    StatusInquerito.concluido => c.sucesso,
    StatusInquerito.arquivado => c.neutro,
  };
}

extension RotuloFiltroInqueritos on FiltroInqueritos {
  String rotulo(Textos t) => switch (this) {
    FiltroInqueritos.emAndamento => t.inqueritoEmAndamento,
    FiltroInqueritos.concluidos => t.inqueritosConcluidos,
    FiltroInqueritos.arquivados => t.inqueritosArquivados,
    FiltroInqueritos.todos => t.filtroTodos,
  };
}

String mensagemErroInquerito(Textos t, ErroInquerito erro) => switch (erro) {
  ErroInquerito.ementaCurta => t.erroEmentaCurta(tamanhoMinimoTextoInquerito),
  ErroInquerito.ementaLonga => t.erroTextoLongo(tamanhoMaximoEmenta),
  ErroInquerito.relatorioCurto => t.erroRelatorioCurto(tamanhoMinimoTextoInquerito),
  ErroInquerito.relatorioLongo => t.erroTextoLongo(tamanhoMaximoRelatorio),
  ErroInquerito.semOcorrencias => t.erroSemOcorrenciasNovas,
};

String mensagemErroInqueritos(Textos t, Object erro) => switch (erro) {
  Falha() => mensagemDeFalha(t, erro),
  InqueritoInvalido(:final erro) => mensagemErroInquerito(t, erro),
  _ => t.erroInesperado,
};
