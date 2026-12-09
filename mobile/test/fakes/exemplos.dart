import 'dart:convert';

import 'package:sgopi_mobile/features/autenticacao/domain/papel.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/sessao.dart';
import 'package:sgopi_mobile/features/autenticacao/domain/usuario.dart';
import 'package:sgopi_mobile/features/notificacoes/domain/notificacao.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/arquivo_evidencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/dados_ocorrencia.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/enums.dart';
import 'package:sgopi_mobile/features/ocorrencias/domain/ocorrencia.dart';
import 'package:sgopi_mobile/features/painel/domain/despacho.dart';
import 'package:sgopi_mobile/features/painel/domain/viatura.dart';

final agora = DateTime.utc(2026, 11, 22, 15);

/// PNG válido de 1×1 pixel, para o download de evidências.
final pngMinimo = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
);

Sessao sessaoDe(Papel papel, {DateTime? expiraEm}) => Sessao(
  token: 'jwt-${papel.codigo}',
  expiraEm: expiraEm ?? agora.add(const Duration(hours: 8)),
  usuario: Usuario(id: 'u-${papel.codigo}', nome: 'Fulano', login: papel.codigo, papel: papel),
);

DadosOcorrencia dadosValidos({List<Envolvido>? envolvidos, String? descricao}) => DadosOcorrencia(
  natureza: 'Furto',
  descricao: descricao ?? 'Subtração de celular na saída do mercado municipal.',
  localizacao: 'Rua Andradas, 100 - Alegrete',
  coordenada: const Coordenada(latitude: -29.78, longitude: -55.79),
  dataHoraFato: agora.subtract(const Duration(hours: 1)),
  envolvidos: envolvidos ?? const [Envolvido(nome: 'Maria Silva', tipo: TipoEnvolvido.vitima)],
);

ArquivoEvidencia foto({String nome = 'foto.jpg', int tamanho = 2048}) =>
    ArquivoEvidencia(caminho: '/tmp/$nome', nome: nome, tamanhoBytes: tamanho);

/// JSON no formato de `OcorrenciaDetalheSchema` do backend.
Map<String, dynamic> detalheJson({
  String id = 'oc-1',
  String status = 'AGUARDANDO_REVISAO',
  int evidencias = 0,
  String protocolo = 'BO-2026-000123',
  String prioridade = 'ALTA',
  String natureza = 'Furto',
  String origem = 'POLICIAL',
  String? hashNarrativa,
  bool? narrativaIntegra,
  List<Map<String, dynamic>> itensApreendidos = const [],
}) => {
  'ocorrencia_id': id,
  'numero_protocolo': protocolo,
  'natureza': natureza,
  'localizacao': 'Rua Andradas, 100 - Alegrete',
  'latitude': -29.78,
  'longitude': -55.79,
  'status': status,
  'data_hora_fato': '2026-11-22T14:00:00+00:00',
  'criada_em': '2026-11-22T14:30:00+00:00',
  'atualizada_em': '2026-11-22T14:30:00+00:00',
  'agente_policial_id': 'u-AGENTE',
  'versao': 1,
  'inquerito_id': null,
  'origem': origem,
  'prioridade': prioridade,
  'descricao': 'Subtração de celular na saída do mercado municipal.',
  'validada_por_id': null,
  'justificativa_revisao': null,
  'desfecho': null,
  'hash_narrativa': hashNarrativa,
  'narrativa_integra': narrativaIntegra,
  'chave_autenticidade': null,
  'arquivada_por_id': null,
  'motivo_arquivamento': null,
  'excluida_por_id': null,
  'motivo_exclusao': null,
  'envolvidos': [
    {
      'id': 'e-1',
      'nome': 'Maria Silva',
      'tipo': 'VITIMA',
      'documento': null,
      'email': null,
      'telefone': null,
    },
  ],
  'tipificacoes': [
    {'artigo': 'Art. 155 CP', 'descricao': 'Furto simples'},
  ],
  'evidencias': [
    for (var i = 0; i < evidencias; i++)
      {
        'id': 'ev-$i',
        'nome_original': 'foto$i.jpg',
        'formato': 'jpeg',
        'tamanho': 1024,
        'hash_sha256': 'a' * 64,
        'enviada_em': '2026-11-22T14:31:00+00:00',
      },
  ],
  'itens_apreendidos': itensApreendidos,
  'historico_status': [
    {
      'de': null,
      'para': 'AGUARDANDO_REVISAO',
      'em': '2026-11-22T14:30:00+00:00',
      'por_id': 'u-AGENTE',
      'justificativa': null,
    },
  ],
};

Notificacao notificacaoDe({
  String id = 'n-1',
  bool lida = false,
  String? ocorrenciaId = 'oc-1',
  String tipo = 'REVISAO_OCORRENCIA',
  Duration ha = const Duration(minutes: 5),
}) => Notificacao(
  id: id,
  titulo: 'Ocorrência BO-2026-000123 devolvida para correção',
  mensagem: 'Falta qualificar a testemunha.',
  tipo: tipo,
  prioridade: 'MEDIA',
  lida: lida,
  criadaEm: agora.subtract(ha),
  link: ocorrenciaId == null ? null : '/minhas?protocolo=BO-2026-000123&ocorrencia=$ocorrenciaId',
);

/// JSON no formato de `ViaturaSchema` (`viaturas_router.py`).
Map<String, dynamic> viaturaJson({
  String id = 'vt-1',
  String prefixo = 'VTR-01',
  String situacao = 'DISPONIVEL',
  double? latitude = -29.7801,
  double? longitude = -55.7901,
  String? registradaEm = '2026-11-22T14:59:50+00:00',
  String sinal = 'OK',
  bool ativo = true,
}) => {
  'id': id,
  'prefixo': prefixo,
  'placa': 'IXZ-1A23',
  'situacao': situacao,
  'latitude': latitude,
  'longitude': longitude,
  'posicao_registrada_em': registradaEm,
  'sinal': sinal,
  'versao': 3,
  'responsavel': 'Sd. Pereira',
  'ativo': ativo,
};

/// JSON no formato de `OrdemDespachoSchema` (`despacho_router.py`).
Map<String, dynamic> ordemJson({
  String id = 'od-1',
  String ocorrenciaId = 'oc-1',
  String viaturaId = 'vt-1',
  bool apoio = false,
}) => {
  'id': id,
  'numero': 'OD-2026-000001',
  'ocorrencia_id': ocorrenciaId,
  'viatura_id': viaturaId,
  'operador_id': 'u-OPERADOR',
  'criada_em': '2026-11-22T14:45:00+00:00',
  'observacoes': null,
  'ativa': true,
  'encerrada_em': null,
  'apoio': apoio,
};

/// Viatura com posição de 10 s atrás (sinal OK no relógio dos testes), salvo indicação.
Viatura viaturaDe({
  String id = 'vt-1',
  String prefixo = 'VTR-01',
  SituacaoViatura situacao = SituacaoViatura.disponivel,
  Coordenada? posicao = const Coordenada(latitude: -29.7801, longitude: -55.7901),
  Duration idadePosicao = const Duration(seconds: 10),
  SinalGps sinal = SinalGps.ok,
}) => Viatura(
  id: id,
  prefixo: prefixo,
  placa: 'IXZ-1A23',
  situacao: situacao,
  posicao: posicao,
  posicaoRegistradaEm: posicao == null ? null : agora.subtract(idadePosicao),
  sinal: posicao == null ? SinalGps.semPosicao : sinal,
  versao: 1,
  responsavel: 'Sd. Pereira',
);

OrdemDespacho ordemDe({
  String id = 'od-1',
  String ocorrenciaId = 'oc-1',
  String viaturaId = 'vt-1',
  bool apoio = false,
}) => OrdemDespacho(
  id: id,
  numero: 'OD-2026-00000${id.substring(id.length - 1)}',
  ocorrenciaId: ocorrenciaId,
  viaturaId: viaturaId,
  criadaEm: agora,
  ativa: true,
  apoio: apoio,
);
