import '../../ocorrencias/domain/enums.dart';
import '../../ocorrencias/domain/ocorrencia.dart';

/// Abas da fila do Delegado, espelhando `GRUPOS_FILA_DELEGADO` de
/// `frontend/src/utils/ocorrenciaDeepLink.ts`.
enum AbaFilaRevisao {
  aguardando(
    FiltroOcorrencias(status: {StatusOcorrencia.aguardandoRevisao}, ordenarPorPrioridade: true),
  ),
  emCorrecao(FiltroOcorrencias(status: {StatusOcorrencia.emCorrecao}, ordenarPorPrioridade: true)),
  validadas(
    FiltroOcorrencias(
      status: {StatusOcorrencia.validada, StatusOcorrencia.emAtendimento},
      ordenarPorPrioridade: true,
    ),
  ),
  encerradas(
    FiltroOcorrencias(
      status: {StatusOcorrencia.rejeitada, StatusOcorrencia.encerrada},
      maisRecentesPrimeiro: true,
    ),
  ),
  arquivadas(
    FiltroOcorrencias(
      status: {StatusOcorrencia.arquivada, StatusOcorrencia.excluida},
      maisRecentesPrimeiro: true,
    ),
  );

  const AbaFilaRevisao(this.filtro);

  final FiltroOcorrencias filtro;
}

/// Filtro padrão da primeira aba: aguardando revisão, mais graves primeiro.
const filtroFilaRevisao = FiltroOcorrencias(
  status: {StatusOcorrencia.aguardandoRevisao},
  ordenarPorPrioridade: true,
);
