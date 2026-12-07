# Revisão Crítica Unificada — SGOPI Sentinela

**Edição vigente:** 2ª rodada, **07/12/2026**, sobre o commit `70b4156` (branch `matheus-Fastapi`, merge da `dev` com a confirmação manual de chegada e o painel tático do mobile). A 1ª rodada (06/12/2026, commit `b234a09`) foi integralmente revista e incorporada aqui; o nome do arquivo mantém a data da 1ª edição para não quebrar referências.

**Natureza do documento:** revisão estática e crítica, **somente leitura**. Nenhum código, teste, configuração, migração ou lógica do repositório foi alterado; este arquivo é o único artefato modificado. Não há trechos de implementação: as recomendações dizem *o quê* e *por quê*, não *como codificar*.

**Fonte única:** este arquivo centraliza os achados de todos os relatórios de análise, refatoração e planejamento anteriores (lista na [§3](#3-documentos-consolidados)). Ele registra o que foi encontrado, o que já foi feito e o que falta fazer. Os demais documentos ficam como registro histórico ou como checklist operacional.

Caminhos do backend são relativos a `backend/src/`; os do frontend, a `frontend/src/`; os do mobile, a `mobile/`.

---

## Sumário

0. [Histórico das rodadas](#0-histórico-das-rodadas)
1. [Método: a revisão em ciclos](#1-método-a-revisão-em-ciclos)
2. [Resumo executivo](#2-resumo-executivo)
3. [Documentos consolidados](#3-documentos-consolidados)
4. [O que já foi feito](#4-o-que-já-foi-feito)
5. [Rastreio dos achados anteriores no código atual](#5-rastreio-dos-achados-anteriores-no-código-atual)
6. [Achados novos desta rodada (N-25 a N-33)](#6-achados-novos-desta-rodada-n-25-a-n-33)
7. [Código *hardcoded* e números mágicos](#7-código-hardcoded-e-números-mágicos)
8. [Inconsistências gerais](#8-inconsistências-gerais)
9. [Padrões de projeto: inventário, coerência e correção](#9-padrões-de-projeto-inventário-coerência-e-correção)
10. [Pontos de melhoria](#10-pontos-de-melhoria)
11. [O que falta fazer — backlog priorizado](#11-o-que-falta-fazer--backlog-priorizado)
12. [Limitações desta revisão](#12-limitações-desta-revisão)

---

## 0. Histórico das rodadas

| Rodada | Data | Commit base | Escopo | Resultado |
| :-: | :--- | :--- | :--- | :--- |
| 1ª | 06/12/2026 | `b234a09` | Repositório inteiro; rastreio dos 78 achados de 08/11 e dos 35 padrões de 16/11 | 73 achados antigos rastreados, 24 novos (N-01 a N-24), 40 padrões avaliados |
| **2ª** | **07/12/2026** | **`70b4156`** | Delta `b234a09..70b4156` (9 commits, 82 arquivos, +5.696/−125 linhas), reverificação de **todos** os 97 achados anteriores, varredura do código novo (backend e mobile) e investigação do histórico de merges | 0 achados antigos corrigidos, **9 novos** (N-25 a N-33), 43 padrões avaliados |

---

## 1. Método: a revisão em ciclos

| Ciclo | Objetivo | O que foi feito nesta rodada |
| :-: | :--- | :--- |
| 1 | **Inventário** | Leitura do documento da 1ª rodada, do `AGENTS.md`, do CI, do `PLANO_MOBILE_2026-12.md` e do delta Git `b234a09..70b4156` (confirmação manual de chegada, constante SHA-256, painel tático, tempo real e local pelo mapa no mobile). |
| 2 | **Verificação** | Cada um dos 73 achados de 08/11 e dos 24 achados N-01 a N-24 foi conferido no código atual (§5). As verificações automáticas foram executadas de novo (§1.1). |
| 3 | **Varredura nova** | Leitura linha a linha do código novo do backend (`confirmar_chegada_viatura.py`, `integridade.py`, entidades de viatura, laudo e ocorrência) e dos pontos de risco do mobile (`painel.dart`, `conexao_tempo_real.dart`, repositórios HTTP do painel, `permissao.dart`, `ambiente.dart`, traduções). Comparação dos nomes de eventos e das permissões entre backend, web e mobile. Investigação de regressões no histórico (`git log --diff-filter=D`, ancestralidade de commits). |
| 4 | **Padrões de projeto** | Reavaliação dos 40 padrões da 1ª rodada e inclusão de 3 novos (P36 Value Object e os padrões do tempo real e do painel no mobile) (§9). |
| 5 | **Consolidação** | Atualização deste arquivo: placar, achados novos, padrões, backlog e pendências dos planos (§11). |

### 1.1 Verificações automáticas executadas (somente leitura)

| Verificação | 1ª rodada (06/12) | **Esta rodada (07/12)** |
| :--- | :--- | :--- |
| `lint-imports` (backend) | 4 contratos mantidos | **4 mantidos, 0 violações** (319 arquivos, 1.919 dependências) |
| `ruff check src tests` | 2 erros I001 | **Os mesmos 2 erros** em `infrastructure/di.py` e `infrastructure/singleton.py`: **o job de backend do CI continua reprovando** (N-01) |
| `ruff format --check` (informativo; o CI não roda) | — | 399 de 464 arquivos seriam reformatados (N-33) |
| `pytest --cov` (sem E2E) | 1.190 passaram, 98,04% | **1.214 passaram**, 13 pulados (E2E sem servidor), cobertura **98,05%** em `domain/` + `application/` |
| `tsc --noEmit` | Sem erros | Sem erros |
| `vitest run` | 81 testes | 16 arquivos, **81 testes**, todos passando (frontend não mudou) |
| `npm audit --omit=dev --audit-level=high` | Não executado | **3 vulnerabilidades (2 altas, 1 moderada): o job de frontend do CI reprova** (N-25) |
| `dart format` / `flutter analyze` / `flutter test` | Não executados | **Não executados**: o SDK do Flutter continua ausente nesta máquina. O mobile tem 25 arquivos e ~152 casos de teste; a revisão foi por leitura. |

> Ambiente: `uv run` local em Python 3.14.5; o CI usa 3.13. Continua sem `.python-version` (H-04).

**Leitura geral:** a suíte cresceu (+24 testes no backend, +~70 casos no mobile) e a arquitetura continua íntegra nos contratos. Mas **nenhum dos 97 achados anteriores foi corrigido** nesta janela, **os dois jobs principais do CI reprovam** e a investigação do histórico mostrou que **trabalho já concluído da Onda 2 foi apagado por um commit de sincronização** (N-26) — parte do backlog "pendente" já existiu pronta e testada.

---

## 2. Resumo executivo

### 2.1 Placar dos achados anteriores (§5)

| Origem | Total | Corrigido | Parcial | Aberto | Variação desde 06/12 |
| :--- | :-: | :-: | :-: | :-: | :--- |
| Análise de 08/11 (E, S, A, 7.x, Q, F, T, H) | 73 | 5 | 15 | 53 | Nenhuma |
| 1ª rodada desta revisão (N-01 a N-24) | 24 | 0 | 0 | 24 | Nenhuma |
| **Total** | **97** | **5** | **15** | **77** | — |

Os commits do período (06–07/12) foram de funcionalidade nova (chegada manual, painel mobile) e de uma única refatoração (constante SHA-256), que **piorou** a validação do laudo (N-27).

### 2.2 Achados novos desta rodada (§6)

| Severidade | Qtde | Destaques |
| :--- | :-: | :--- |
| **Alta** | 2 | `npm audit` reprova o CI do frontend por `react-router` vulnerável (N-25); o commit `41ea95a` apagou ~3.200 linhas, **16 arquivos de trabalho concluído continuam ausentes** (motor de conexões e manchas no domínio, porta de e-mail do alerta, testes de caracterização) (N-26) |
| **Média** | 3 | Laudo voltou a aceitar hash não hexadecimal (regressão de `e49cc8e` introduzida no merge) (N-27); endpoint de confirmação manual de chegada sem nenhuma tela no web ou no mobile (N-28); lógica de chegada duplicada com evento de tempo real em dois formatos (N-29) |
| **Baixa** | 4 | Cadastro de viatura não publica evento (N-30); constantes configuráveis do servidor copiadas como literais nos clientes (N-31); painel mobile com recargas concorrentes sem ordem e erros engolidos sem log (N-32); formatação não uniforme e não verificada (N-33) |

### 2.3 Padrões de projeto (§9)

43 padrões avaliados: **21 ✅ completos**, **17 🟡 parciais** e **5 ❌ ausentes onde caberiam**. Mudanças nesta rodada: P36 (Value Object) entra como 🟡 por causa de N-27; os padrões de tempo real do mobile (M6, reconexão com espera crescente) e de estado imutável do painel (M7, 🟡 por N-32) entram no inventário; P11 ganha um novo comando auditado escrito à mão (`ConfirmarChegadaViatura`). Para P19/P20 (Strategy e Parameter Object nas heurísticas) existe **implementação pronta no histórico** (N-26).

### 2.4 Estado do CI no commit analisado

| Job | Estado | Causa |
| :--- | :-: | :--- |
| Backend — Arquitetura Hexagonal & Testes | ❌ | `ruff` I001 (N-01) |
| Backend — Migrações no PostgreSQL 16 | Não verificado | Exige PostgreSQL 16 |
| Frontend — Typecheck & Build | ❌ | `npm audit --audit-level=high` (N-25) |
| Mobile — Flutter | Não verificado | SDK ausente |

---

## 3. Documentos consolidados

| Documento | Data | Conteúdo | Situação após esta rodada |
| :--- | :--- | :--- | :--- |
| [`docs/implementacao/ANALISE_CRITICA_2026-11-08.md`](docs/implementacao/ANALISE_CRITICA_2026-11-08.md) | 08/11 | 78 achados (E, S, A, Q, F, T, H) | **Histórico.** Estado de cada item na §5 |
| [`docs/implementacao/ANALISE_PADROES_DE_PROJETO_2026-11-16.md`](docs/implementacao/ANALISE_PADROES_DE_PROJETO_2026-11-16.md) | 16/11 | Padrões na Onda 2 | Histórico (já marcado como substituído) |
| [`docs/implementacao/ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md`](docs/implementacao/ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md) | 16/11 | 35 padrões pós-merge | **Desatualizado** (P05, P10–P13 evoluíram em 04/12); retrato atual na §9 |
| [`docs/implementacao/PLANO_REFATORACAO_2026-11.md`](docs/implementacao/PLANO_REFATORACAO_2026-11.md) | 06/11 → 06/12 | Ondas 0–5 com caixas de seleção | **Vigente como checklist**, com três problemas: cabeçalho e métricas de 16/11 (N-14); o subitem `TAMANHO_HASH_SHA256` foi marcado como feito (`bc079fd`) embora entregue menos que `e49cc8e` já entregara (N-27); itens dados como pendentes têm implementação recuperável no histórico (N-26) |
| [`docs/implementacao/PLANO_MOBILE_2026-12.md`](docs/implementacao/PLANO_MOBILE_2026-12.md) | 06/12 | Conclusão do app (Fade e Gustavo) | **Vigente.** F0–F4 (fundação, painel, despacho, sinal de GPS, encerramento) entregues; terminal da viatura, abas da fila, integridade/apreensões no detalhe, APK de release e verificação Flutter pendentes (§11.2) |
| [`mobile/ARQUITETURA.md`](mobile/ARQUITETURA.md) e [`mobile/README.md`](mobile/README.md) | 06/12 | Guia do app | Vigentes; atualizados com o painel |
| [`docs/RELATORIO_REFATORACAO_2026-11.md`](docs/RELATORIO_REFATORACAO_2026-11.md) | 16/11 | Ondas 0 e 1 | Histórico |
| [`docs/RESUMO_CONTRIBUICOES_2026-11.md`](docs/RESUMO_CONTRIBUICOES_2026-11.md) | 16/11 | Auditoria tipada e paginação | Histórico; "seletor de registros nos modais" segue pendente |
| [`docs/implementacao/GUIA_REFATORACAO_2026-11_EXPLICADO.md`](docs/implementacao/GUIA_REFATORACAO_2026-11_EXPLICADO.md) | 09/11 | Versão didática do plano | **Desatualizado** (dá a Onda 2 como concluída em 09/11; ver N-26) |
| [`docs/implementacao/RELATORIO_SEPARACAO_LISTA_DETALHE.md`](docs/implementacao/RELATORIO_SEPARACAO_LISTA_DETALHE.md) | 23/11 | Rotas de detalhe | Histórico (entregue) |
| [`docs/implementacao/RELATORIO_CRUD_FROTA_GUSTAVO.md`](docs/implementacao/RELATORIO_CRUD_FROTA_GUSTAVO.md) | 16/11 | CRUD de frota | Histórico (entregue) |
| [`docs/implementacao/COMPLEMENTO-RF04-despacho-autoridade.md`](docs/implementacao/COMPLEMENTO-RF04-despacho-autoridade.md) | — | Despacho na validação | Histórico (entregue) |
| [`docs/implementacao/CORRECAO_CONEXAO_BANCO_2026-10-05.md`](docs/implementacao/CORRECAO_CONEXAO_BANCO_2026-10-05.md) | 05/10 | Porta do banco local | Histórico |
| [`docs/implementacao/ETAPA-09-testes-e2e.md`](docs/implementacao/ETAPA-09-testes-e2e.md) | 14/09 | Testes E2E iniciais | Histórico (o plano pede marcá-lo) |
| [`docs/PLANEJAMENTO_DESENVOLVIMENTO.md`](docs/PLANEJAMENTO_DESENVOLVIMENTO.md) | set/out | Sprints 2–5 | Histórico (o plano pede marcá-lo) |
| [`docs/DOCUMENTACAO_DE_ENGENHARIA.md`](docs/DOCUMENTACAO_DE_ENGENHARIA.md) | — | Fonte da verdade | **Vigente**, com 6 divergências do código (§8.3) |

---

## 4. O que já foi feito

Entregas registradas, com o commit de referência.

### 4.1 Onda 0 — Bugs e segurança (06–08/11) ✅

| Entrega | Commit |
| :--- | :--- |
| Sigilo de ofícios verificado na consulta e na resposta | `afe0f61` |
| Sigilo não vaza por notificações nem pelo WebSocket | `2cd61e6` |
| Frontend deixou de enviar `RESTRITO` (valor inexistente) | `8bc04d6` |
| Data operacional em `America/Sao_Paulo` nas medidas | `fe5dccc` |
| Filtro de ofícios no SQL (antes do `LIMIT`) | `afe0f61` |
| Numeração de ofícios por UPSERT | `17eda28` |
| Permissão de inquéritos unificada no backend (o frontend **não** foi alinhado — F-01) | `a93a08b` |
| Relógio fora das entidades; falha silenciosa passou a ser logada | `bd3d83a` |
| Fakes alinhadas ao SQL e testes de contrato | `302eccf` |
| Dependência vulnerável do frontend | `e96de24` |

### 4.2 Onda 1 — Fundações de domínio (08–16/11) ✅

Catálogo `Permissao` (`2f254c1`); eventos de auditoria tipados com registro automático e `GET /v1/auditoria/catalogo` (`5a50e76` … `a03026f`, `e386c3f`); máquina de estados genérica e mixin `Versionado` (`de2b4fe`); `exigir_texto`/`interpretar_enum` (`8b281d1`); regras de volta às entidades (`904d547`); escala única de prioridade e enums (`b97f3aa`); hash da narrativa por estratégia (`e7daa55`).

### 4.3 Onda 3 (persistência) e Onda 4 (frontend) — parte entregue

| Entrega | Commit |
| :--- | :--- |
| Data Mappers para todos os agregados | `2f436f3` … `0b8d050` |
| `GeradorSequencialSQLAlchemy` único | `096f773`, `87ec67a` |
| Porta única `GeradorNumeroSequencial` + `TipoDocumentoSequencial` | `3f339c9` … `5af0841` |
| `RepositorioVersionadoSQLAlchemy` (base dos 5 repositórios versionados) | `f99c7f7`, `2f35ccc` |
| Trilha de auditoria com catálogo, paginação no servidor e período | `ecf1189`, `a32b531`, `49ec746`, `d033044` |
| CRUD de frota com exclusão lógica | `8a4ed09` … `558adb9` |
| Rotas de detalhe dedicadas e portal cidadão responsivo | `32b643d`, `3f5f9b4` |
| Conexão WebSocket única compartilhada no frontend | pré-merge (P30) |

### 4.4 Lote de 04/12/2026 (integrado em `b234a09`)

| Entrega | Commit |
| :--- | :--- |
| `downgrade` da migração 0008 lê o nome real da FK; CI desce até `base` | `c9c6dd3`, `98493b0` |
| Fakes versionadas de inquérito, laudo e medida + contrato de concorrência | `23799e8`, `d7e2278`, `0abac7d` |
| `obter_ou_falhar` genérico e `_comum.py` por pacote | `c13e007` … `b2ee260` |
| **`ComandoAuditado`** (Template Method) em 13 comandos | `5a364cd` … `910937a` |
| `_mapeadores.py` em 7 pacotes | `d311ea3`, `88c4bea` |
| Renovar/revogar medida devolvem `alerta_vencimento_enviado_em` | `834b0f8` |
| `chave` i18n nos erros de alerta, ofício e medida | `4e85be5` |
| Sufixo `UseCase` removido | `7ebb581` |
| **UoW obrigatória** em notificação, interagências, inteligência e alerta | `6287df0` |
| DTOs de saída nas portas de notificações, ofícios, áreas de risco e alerta | `0c1b6fc`, `431383c`, `780f84c`, `b481a0b` |
| 36 traduções de erro + teste AST de cobertura de chaves | `c45a35d`, `4e7d74b` |

### 4.5 Lote de 05/12/2026

| Entrega | Commit |
| :--- | :--- |
| Singleton preguiçoso e thread-safe, registro `SINGLETONS` e encerramento no `lifespan` | `ae9908c` |
| App mobile Flutter (Agente e Delegado) com arquitetura hexagonal e teste de arquitetura | `0ffaf1c` (via merge) |
| Commit de sincronização que **também removeu** trabalho da Onda 2 (ver N-26) | `41ea95a` |

### 4.6 Lote de 06–07/12/2026 (integrado em `70b4156`) — novo nesta rodada

| Entrega | Commit | Observação da revisão |
| :--- | :--- | :--- |
| Plano de conclusão do app mobile | `cf6d5f1` | Vigente (§11.2) |
| Mobile: conexão de tempo real única com reconexão, permissões do RF02 e mapa base | `97cac42` | Bem estruturado (M6) |
| Mobile: painel tático da Central com despacho, encerramento e disponibilidade | `82d04e6` | Ver N-32 |
| Mobile: local da ocorrência pelo mapa, filtros e Delegado no painel | `0a3561b` | — |
| `TAMANHO_HASH_SHA256` em `domain/shared/integridade.py` | `bc079fd` | Ao entrar no merge, removeu `eh_hash_sha256` e a validação hexadecimal do laudo (N-27) |
| Confirmação manual de chegada ao local (RF02/UC02) — `POST /v1/viaturas/{id}/confirmar-chegada` | `538979f` | Correta no fluxo e testada, mas sem cliente (N-28) e duplicando a chegada por GPS (N-29) |
| Documento unificado da 1ª rodada | `9a9b6fe` | Mensagem fora do Conventional Commits (N-13) |

---

## 5. Rastreio dos achados anteriores no código atual

**Legenda:** ✅ Corrigido · 🟡 Parcial · ❌ Aberto. "Evidência" aponta onde o estado atual foi conferido em `70b4156`. Itens sem mudança desde 06/12 mantêm a evidência da 1ª rodada, revalidada.

### 5.1 Erros e falhas de comportamento

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| E-01 | Manchas criminais contam `EXCLUIDA`/`REJEITADA`/`ARQUIVADA`; janela de dias aplicada em Python depois do `LIMIT 500`; usa `criada_em` em vez de `data_hora_fato`; agrupamento guloso | ❌ | `calcular_areas_risco.py:52-58`: `FiltroOcorrencias(limit=500, mais_recentes_primeiro=True)` sem `status`; janela `o.criada_em >= limite_dias` em Python. Existe `ESTADOS_VISIVEIS_POR_PADRAO` (`domain/ocorrencia/status.py`) e não é usado. Solução já implementada em `76eb2b3` e apagada (N-26) |
| E-02 | Alerta de vencimento: evento antes do commit, notificação fora da transação, sem `ator.exigir`, modo manual sem guarda, varredura truncada em 500 | 🟡 | Medida + auditoria no mesmo commit (l.136-139). Continua: `salvar(notif)` fora da UoW (l.192), `publicar` em seguida sem commit (l.195), sem `ator.exigir`, `limit=500` (l.96) |
| E-03 | SMTP síncrono dentro da requisição | ❌ | Inalterado |
| E-04 | UC12 documentado como rotina diária, implementado como botão | ❌ | Inalterado |
| E-05 | Laudo: `perito_id` sobrescrito; arquivo gravado antes de validar; só extensão `.pdf`; status sem máquina de estados | 🟡 | `anexar_laudo.py:62` grava antes de `anexar_laudo_concluido` (l.63); `perito_id=ator.id` (l.64). **Piorou** na validação do hash (N-27) |
| E-06 | Evidência: arquivo órfão se o commit falhar | ❌ | Inalterado |
| E-07 | Ciência de alerta marca a notificação como lida para todos; não confere o tipo | ❌ | `calcular_areas_risco.py:213-218`: `obter_por_id` fora da UoW, `marcar_lida` global, sem checar `ALERTA_CRITICIDADE` |
| E-08 | `ResponderComunicacaoInteragencias` não publica evento | ❌ | `gerir_comunicacoes.py:185-193` recebe e guarda o publicador; só `EnviarComunicacao` publica (l.139) |
| E-09 | Alerta de criticidade sem `ator.exigir` | 🟡 | Entrada tipada; sem `ator.exigir(Permissao.EMITIR_ALERTA_TATICO)` |
| E-10 | `EXCLUIDA` "terminal absoluto" fora de `ESTADOS_TERMINAIS` | 🟡 | `status.py:50` ainda só `{REJEITADA, ENCERRADA}`; e os dois "terminais" aceitam `ARQUIVAR` (l.70-77), contradizendo o nome |
| E-11 | `assert` em fluxo de produção | ❌ | `autenticar_usuario.py:72` |

### 5.2 Segurança e LGPD

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| S-01 | IDOR na ciência de alerta | ❌ | `ConfirmarCienciaAlerta` não chama `destinada_a` |
| S-02 | `X-Forwarded-For` lido pela esquerda | 🟡 | Só aceito de proxy confiável (`deps.py:46`), mas usa o primeiro valor (`deps.py:47`) — N-05 |
| S-03 | Limitador em memória sem expurgo; sem limite por conta | ❌ | `limitador_em_memoria.py`: chaves abaixo do máximo nunca saem de `_tentativas` |
| S-04 | Enumeração de login por tempo de resposta | ❌ | `_motivo_falha` retorna antes do Argon2 para login inexistente/inativo |
| S-05 | WebSocket mantém usuário desativado conectado | ❌ | `tempo_real_router.py:62-66`: o *keep-alive* só reavalia a expiração |
| S-06 | `GET /areas-risco` sem `Permissao` | ❌ | `inteligencia_router.py:84-91` usa `ator_atual`; o caso de uso nem recebe `ator` |
| S-07 | `departamento_origem` declarado pelo cliente | ❌ | `interagencias_router.py:44,58,68` (`str`) |
| S-08 | Casos de uso sem defesa em profundidade | ❌ | Nenhum `exigir` em `emitir_alerta_vencimento.py` nem em `inteligencia/*.py` |
| S-09 | CSP com `ws:`/`wss:` genéricos | ❌ | `frontend/vite.config.ts:18` |
| S-10 | PAT por `--token`; Postgres `admin`; JWT sem `iss`/`aud`; estado em processo | ❌ | `docker-compose.yml:11`; `provedor_token_jwt.py:24-30` (claims sem `iss`/`aud`) |

### 5.3 Arquitetura e acoplamento

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| A-01 | `di.py` *God Module* | 🟡 | **1.241 linhas** (+15 com a chegada manual); `connection.py:22` cria o engine no import |
| A-02 | *Driven adapters* em `adapters/inbound/simulador` | ❌ | `roteador.py`, `resolvedor_destino.py` |
| A-03 | Dois mecanismos para o destino da viatura | ❌ | `di.py:708` (`destino_de`) e `di.py:731` (`ResolvedorDestinoSessao`) |
| A-04 | Regra de negócio na borda HTTP | ❌ | `viaturas_router.py:209-230`; limites de upload em `laudos_router.py:163` e `evidencias_router.py:41` |
| A-05 | Casos de uso importando outros pacotes | 🟡 | `despacho/` ainda importa de `ocorrencia/` e `viatura/` |
| A-06 | Laudo usa armazenamento e limite da evidência | ❌ | `laudos_router.py:163` usa `settings.evidencias_tamanho_maximo_bytes` |
| A-07 | Contratos do `import-linter` ausentes | ❌ | Continuam 4 |

### 5.4 Padrões recomendados em 08/11

| ID | Recomendação | Estado | Observação |
| :-- | :--- | :-: | :--- |
| 7.1 | Parameter Object / Provider no composition root | 🟡 | Tuplas, `**kw` sem tipo (`di.py:693,746,805`) e provider morto (`di.py:1084`) |
| 7.2 | Template Method + Null Object | 🟡 | `ComandoAuditado` com 13 adotantes; sem Null Object |
| 7.3 | Publicar só após commit (Outbox) | ❌ | Garantia manual; o alerta de vencimento viola |
| 7.4 | Fábrica de notificações | ❌ | Inalterado |
| 7.5 | Template de e-mail fora do caso de uso | ❌ | HTML ainda em `emitir_alerta_vencimento.py`. **Já existiu resolvido** (`2ee24aa`: `PortaEmailAlertaVencimento` + adaptador) e foi apagado em `41ea95a` (N-26) |
| 7.6 | `TipoEvento` Enum + registro de audiência | ❌ | Tipos como texto no backend, no web e agora também no mobile (N-32) |
| 7.7 | Fonte única de permissões no frontend | ❌ | F-01 |
| 7.8 | Geradores de número unificados | ✅ | `3f339c9` … `5af0841` |
| 7.9 | Data Mapper + repositório versionado | ✅ | `2f436f3` … `2f35ccc` |
| 7.10 | Scripts de cadastro de issues | ❌ | 3 scripts repetidos em `scripts/` |
| 7.11 | Escala de prioridade única incluindo notificação | ❌ | Três escalas convivem |

### 5.5 Qualidade de código

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| Q-01 | Casos de uso devolvendo `dict` | ✅ | DTOs em todas as portas citadas |
| Q-02 | `CalcularAreasRisco.executar` longo | ❌ | ~85 linhas, `list[list]` (l.65) |
| Q-03 | `_processar_alerta_medida` longo | 🟡 | ~80 linhas |
| Q-04 | `METROS_POR_KM` redefinido | ❌ | Existe em `domain/shared/geo.py:14`, mas é redefinido em `calcular_areas_risco.py:31` e `buscar_conexoes.py:53`, e `registrar_posicao_viatura.py:82` usa o literal `* 1000`. `e49cc8e` havia unificado (N-26) |
| Q-05 | `except Exception` amplo | ❌ | 19 ocorrências; `gerenciador_conexoes.py:66-67` com `pass` sem log |
| Q-06 | `type: ignore[arg-type]` (`WebSocket` como `Request`) | ❌ | `tempo_real_router.py:52` |
| Q-07 | `type: ignore[union-attr]` | ❌ | `domain/despacho/servico_proximidade.py:27` |
| Q-08 | Limites de paginação sem padrão | ❌ | `despachar_viatura.py:124` (`500` literal), `LIMITE_MAXIMO = 200` (`consultar_ocorrencias.py:23`), `limit=500` em dois casos de uso |
| Q-10 | `DespacharViatura` sem `exigir_despachavel` | ✅ | `despachar_viatura.py:61` |
| Q-12 | Comentários com referência a *tickets* sem link | ❌ | 21 ocorrências em `src/` |
| Q-13 | Validador do `Settings` muta o segredo | ❌ | `settings.py:114-115` |
| Q-14 | Segredos sem `SecretStr` | ❌ | `settings.py:29,52,91` |

### 5.6 Frontend

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| F-01 | Rotas e menu divergem do backend | ❌ | `App.tsx:61-74` inalterado (§8.2) |
| F-02 | Sem ESLint | ❌ | — |
| F-03 | Estilos inline | 🟡 | 686 `style={{` |
| F-04 | Páginas gigantes | ❌ | `InqueritosPage` 1.362 … `PainelTaticoPage` 740 linhas |
| F-05 | *Polling* | 🟡 | 15 s (`useNotificacoes.ts:6`) e 30 s (`Sidebar.tsx:221`) |
| F-06 | Tipos de paginação redeclarados | 🟡 | 5 `Pagina*` locais ao lado de `Pagina<T>` |
| F-07 | Cobertura de testes | 🟡 | 81 Vitest; 13 specs Cypress, nenhum para inquéritos, laudos, medidas e interagências |
| F-10 | CSP genérica | ❌ | = S-09 |

### 5.7 Testes

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| T-01 | Sem testes de regressão para E-01, E-02, E-05, E-07, S-01, S-02 | ❌ | Os testes de caracterização de áreas de risco e do motor de conexões existiram e foram apagados (N-26) |
| T-02 | `CriarNotificacao` sem UoW | ✅ | — |
| T-03 | Fakes fora de `tests/fakes/` | 🟡 | Inalterado |
| T-04 | Cobertura só de `domain/` + `application/` | ❌ | — |
| T-05 | E2E pulados localmente | ❌ | 13 pulados |
| T-07 | Sem teste de volume | ❌ | — |

### 5.8 Build, dependências e higiene

| ID | Achado | Estado |
| :-- | :--- | :-: |
| H-01 | `backend/package-lock.json` vazio versionado | ❌ |
| H-02 | `.gitignore` ignora `*.lock` (afeta `uv.lock` e `pubspec.lock`) | ❌ |
| H-03 | `httpx2` ao lado de `httpx` | ❌ |
| H-04 | Sem `.python-version` | ❌ |
| H-05 | Versão da API `0.2.0` × projeto `0.1.0` | ❌ |
| H-06 | `.cursorrules` e `copilot-instructions.md` repetem o `AGENTS.md` (o Copilot não cita o mobile) | ❌ |
| H-07 | `UP042` ignorado | ❌ |
| H-08 | Pre-commit e CI sem ESLint | ❌ |

### 5.9 Achados da 1ª rodada (N-01 a N-24)

Todos seguem **abertos**. A descrição completa de cada um está mantida abaixo, com a evidência revalidada.

| ID | Sev. | Achado | Evidência em `70b4156` |
| :-- | :-: | :--- | :--- |
| N-01 | Alta | CI do backend reprova no `ruff` (I001) | `infrastructure/di.py:8`, `infrastructure/singleton.py:1` |
| N-02 | Alta | Motor de conexões só avalia as 150 validadas **mais antigas** (`LIMITE_CANDIDATAS = 150`, filtro sem `mais_recentes_primeiro`) | `buscar_conexoes.py:30,379`; padrão ascendente em `repositorio_ocorrencia.py:24` |
| N-03 | Alta | `marcar_alerta_vencimento_enviado` não chama `_tocar()`: varreduras concorrentes enviam o alerta duas vezes | `domain/medida_protetiva/entity.py:196-198` |
| N-04 | Alta | `AnexarLaudo` grava o PDF antes da validação, dentro do `ComandoAuditado` | `anexar_laudo.py:62-63` |
| N-05 | Alta | `X-Forwarded-For` forjável atrás do proxy confiável (lê o primeiro IP) | `deps.py:47` |
| N-06 | Média | Escrivão sem nenhuma tela no web | `App.tsx:61-74` |
| N-07 | Média | Varredura de alertas aborta no primeiro erro após e-mails já enviados | `emitir_alerta_vencimento.py:100-111` |
| N-08 | Média | `alertas_enviados` conta toda medida processada | `emitir_alerta_vencimento.py:220-225` |
| N-09 | Média | `DepartamentoSeguranca` existe e não valida a entrada | `domain/interagencias/entity.py:107,131` |
| N-10 | Média | Posição da frota e eventos operacionais para qualquer papel | `audiencia.py:21-38,78-82` |
| N-11 | Média | Caso de uso depende da porta de entrada de outro (`InterfaceCalcularAreasRisco`) | `buscar_conexoes.py:365-372` |
| N-12 | Média | CI sem trava de lockfile (`npm ci \|\| npm install`, `uv sync` sem `--locked`), sem auditoria Python, sem Cypress | `.github/workflows/ci.yml` |
| N-13 | Média | Hook não instalado (`core.hooksPath` vazio); hook ensina `--no-verify`; **38** commits sem merge fora do Conventional Commits, inclusive `9a9b6fe` | `git config`, `.githooks/` |
| N-14 | Média | Documentação de estado desatualizada | `PLANO_REFATORACAO_2026-11.md:3,13-24`; `README.md:47,162-165` (cita `jose`, 1.081 testes, 16 Vitest em 5 arquivos, 8 specs Cypress; hoje 1.214, 81 em 16 e 13 specs) |
| N-15 | Média | Sem testes de contrato para notificação, interagências, usuário e ordem de despacho | `tests/integration/contratos/` (3 arquivos) |
| N-16 | Baixa | `Singleton.__call__ -> T` devolve `T \| None`; sem *docstring* de módulo | `singleton.py:15-21` |
| N-17 | Baixa | `ConcluirInquerito` em arquivo de consulta | `consultar_inqueritos.py:72` |
| N-18 | Baixa | Divisão por `cos(latitude)` sem piso | `simulador_telemetria.py:290` |
| N-19 | Baixa | Número de ofício consumido fora da UoW na resposta | `gerir_comunicacoes.py:217` |
| N-20 | Baixa | Tipagem incompleta em código recente | `deps.py`; `viaturas_router.py`; `di.py:693,703,746,805` |
| N-21 | Baixa | Ciência de alerta lê fora da UoW e converte o id no caso de uso | `calcular_areas_risco.py:206-214` |
| N-22 | Baixa | Provider morto `get_criar_notificacao` | `di.py:1084` |
| N-23 | Baixa | Mobile: URL padrão `http://10.0.2.2:8000` também em *release* | `mobile/lib/core/config/ambiente.dart:6-9` |
| N-24 | Baixa | `/health` e `main.py` usam SQLAlchemy fora dos contratos | `main.py` |

Detalhamento dos achados de severidade alta e média da 1ª rodada:

- **N-02** — Com mais de 150 ocorrências validadas, as mais recentes (as mais relevantes para um inquérito novo) nunca entram como candidatas, sem aviso. Mesma classe de defeito de E-01: corte por `LIMIT` antes do critério de negócio. O motor ainda consome as manchas de E-01, que incluem ocorrências excluídas.
- **N-03** — Sem nova versão, o repositório versionado (`persistence/_concorrencia.py`) não detecta a gravação concorrente: dois cliques, ou uma varredura e um alerta manual, enviam o mesmo e-mail duas vezes. Contradiz "alerta emitido exatamente uma vez" (`DOCUMENTACAO_DE_ENGENHARIA.md:939`). Em `viatura/entity.py` a posição GPS também não versiona, aparentemente de propósito (telemetria de 1 Hz), mas sem comentário que registre a decisão.
- **N-04** — O `ComandoAuditado` promete que "qualquer falha desfaz o conjunto" (`_base.py:20-23`). A gravação em disco não participa da transação: um laudo já concluído ou um conflito de versão deixa o arquivo órfão.
- **N-05** — Proxies acrescentam o IP real ao **fim** do cabeçalho; o primeiro valor é escolhido pelo cliente e entra nos limitadores e na auditoria (RNF03).
- **N-06** — O Escrivão tem `CONSULTAR_MEDIDAS` e `ENVIAR_OFICIO` no backend, mas nenhuma rota no web; `ComunicacaoInteragenciasPage.tsx:36` ainda inclui `ESCRIVAO` num cálculo que nunca roda para esse papel.
- **N-07/N-08** — Sem isolamento de falha por item, um erro na medida *k* devolve erro ao usuário depois de *k−1* e-mails enviados; a nova tentativa reenvia (agravado por N-03). A métrica `alertas_enviados` não distingue sucesso de falha de envio.
- **N-09** — O enum `DepartamentoSeguranca` é exposto pelo router, mas o request aceita `str` livre e o domínio só exige texto não vazio (sem `chave` i18n).
- **N-10** — A posição em tempo real da frota é dado operacional sensível; Perito e Escrivão, sem `ACOMPANHAR_ATENDIMENTO` na API REST, recebem-na pelo WebSocket.
- **N-11** — Portas de entrada são contrato dos *driving adapters*. Consumi-las dentro de outro caso de uso encadeia casos de uso e faz as regras de E-01 vazarem para o RF06. A solução (serviço de domínio de manchas) **existiu** em `76eb2b3` (N-26).
- **N-12 a N-15** — Ver tabela; N-12 ganha relevância com N-25 (o `npm audit` é o único portão de dependências e está vermelho).

---

## 6. Achados novos desta rodada (N-25 a N-33)

### Severidade alta

#### N-25 · O job de frontend do CI reprova no `npm audit`
O passo `npm audit --omit=dev --audit-level=high` (`.github/workflows/ci.yml`) encontra **3 vulnerabilidades em dependências de produção**:

| Pacote | Faixa afetada | Severidade | Avisos |
| :--- | :--- | :-: | :--- |
| `react-router` (via `react-router-dom ^7.18.4`) | 7.0.0 – 7.18.4 | **Alta** (2) | GHSA-2rq8-3rm6-2w8f (DoS por expansão do manifesto de rotas no SSR) e GHSA-qhgm-jj2j-75wj (*prototype pollution* no desserializador `turbo-stream`) |
| `i18next` | < 26.3.4 | Moderada | GHSA-6jcc-5g8w-32mx (`deepExtend` percorre objetos herdados) |

O impacto real é **baixo** para esta SPA (os dois avisos altos atingem renderização no servidor e o modo de dados com `turbo-stream`, que o frontend não usa), mas o portão do CI é binário: **o job falha**. Somado a N-01, os **dois jobs principais do CI estão vermelhos** no commit analisado. O aviso do `react-router` tem correção sem quebra; o do `i18next` exige versão maior. A lista depende da base de avisos do dia da execução.

#### N-26 · Trabalho concluído da Onda 2 foi apagado por um commit de sincronização e segue fora do código
O commit `41ea95a` ("[feat] - sincronização repositório", 05/12) alterou 84 arquivos com **−3.176 linhas**. O merge `b234a09` restaurou parte (o que também existia na `dev`), mas **16 arquivos continuam ausentes** em `70b4156`, embora seus commits de origem sejam ancestrais de `HEAD`:

| Ausente | Resolvia | Commit de origem |
| :--- | :--- | :--- |
| `domain/inteligencia/manchas.py` + `test_manchas.py` + `test_areas_risco_caracterizacao.py` | Serviço de domínio de manchas com `ParametrosAreasRisco` (E-01 parcial, N-11, P19/P20, Q-02) | `76eb2b3` |
| `domain/inquerito/motor_conexoes.py` + `test_motor_conexoes.py` + `test_conexoes_caracterizacao.py` | Motor de conexões no domínio com Strategy e `ParametrosMotorConexoes` (P19/P20) | `69e8d6c`, `4f33972` |
| `ports/outbound/porta_email_alerta_vencimento.py` + `adapters/outbound/email/email_alerta_vencimento.py` + teste | Template de e-mail fora do caso de uso (7.5, Q-03) | `2ee24aa` |
| Usos de `METROS_POR_KM`, `eh_hash_sha256`, `LIMITE_VARREDURA` | Q-04, N-27, limite nomeado | `e49cc8e` |
| `use_cases/inteligencia/alertas_criticidade.py` + teste | Separação dos alertas de criticidade (hoje `ConfirmarCienciaAlerta` mora em `calcular_areas_risco.py`) | — |
| `domain/shared/numeracao.py`, `gerador_numero_sequencial_sqlalchemy.py`, `test_numeracao.py`, `test_persistencia_numeracao.py` | Variante anterior da numeração | Superada por `TipoDocumentoSequencial` — **não recuperar** |
| `use_cases/usuario/_mapeadores.py`, `test_comandos_criacao_caracterizacao.py`, `test_mapeadores_medida_inquerito.py` | Mapeador de usuário; caracterização de instaurar inquérito e solicitar laudo | — |

Consequências:
1. O `PLANO_REFATORACAO_2026-11.md` trata como **pendentes** itens que já foram feitos, testados e documentados como "Onda 2 concluída" (`c9ed4b7`, `GUIA_REFATORACAO`), sem registrar a perda. A equipe pode reimplementar do zero algo que pode ser **recuperado e adaptado** a partir do histórico.
2. Testes de caracterização e de regressão sumiram junto (piora T-01), por isso nenhum teste acusou a perda: a suíte continuou verde.
3. É a **terceira** perda por merge registrada (Onda 2 em 16/11, este commit em 05/12 e N-27 em 07/12). Os merges não estão sendo conferidos contra os dois pais, e o commit de sincronização não seguiu a convenção que explicaria seu escopo (N-13).

A recuperação não é automática: parte do código apagado é anterior a mudanças estruturais posteriores (auditoria tipada, UoW obrigatória, DTOs de saída). Por exemplo, `alertas_criticidade.py` ainda montava `RegistroAuditoria` à mão. Cada peça precisa ser revista antes de voltar.

### Severidade média

#### N-27 · Regressão: o laudo voltou a aceitar hash SHA-256 não hexadecimal
- `e49cc8e` (08/11) criou `eh_hash_sha256` em `domain/shared/integridade.py` e fez o laudo recusar 64 caracteres não hexadecimais, "como a evidência já fazia".
- `bc079fd` (06/12, feito a partir da `dev`, que não tinha esse arquivo) criou o mesmo módulo só com a constante. No merge `70b4156`, essa versão substituiu a anterior: `eh_hash_sha256` foi removido, `LaudoPericial.anexar_laudo_concluido` passou a conferir **só o tamanho** (`domain/laudo/entity.py:135`), e `Evidencia` voltou a validar o alfabeto com um literal `"0123456789abcdef"` (`domain/ocorrencia/entity.py:135`).
- O teste `test_anexar_laudo_aceita_hash_com_tamanho_exato_sem_normalizar` (caso `so_tamanho_e_conferido`, `tests/unit/domain/test_laudo_entity.py:128-130`) **fixa a regra mais fraca** como comportamento esperado.
- O plano marca o subitem como concluído e a *docstring* do módulo diz que "cada entidade mantém a própria validação", o contrário do objetivo do item (uma regra só).

Risco prático baixo, porque `AnexarLaudo` calcula o hash no servidor. Mas o invariante de domínio (RNF03) ficou mais fraco, dois agregados validam o mesmo conceito de formas diferentes, e o episódio confirma o problema de processo de N-26.

#### N-28 · Confirmação manual de chegada sem nenhum cliente
`POST /v1/viaturas/{id}/confirmar-chegada` (`viaturas_router.py:110-120`, commit `538979f`) não é chamado pelo web (`frontend/src`) nem pelo mobile (`mobile/lib`). O Operador não tem como usar o recurso. Há também divergência de leitura do requisito: o caso de uso cita "UC02, Cenário de Exceção I", mas a documentação descreve essa exceção como **seleção manual da viatura** por posição informada via rádio, com sinal de GPS desatualizado (`DOCUMENTACAO_DE_ENGENHARIA.md:543`), não como confirmação de chegada. A funcionalidade é razoável, mas falta registrá-la na documentação (ou no `PLANO_MOBILE`, tela da Central) para não ficar como endpoint órfão.

#### N-29 · Regra de chegada duplicada e evento de tempo real em dois formatos
A chegada por GPS (`RegistrarPosicaoViatura._detectar_chegada`, `registrar_posicao_viatura.py:72-98`) e a manual (`ConfirmarChegadaViatura._registrar_chegada`, `confirmar_chegada_viatura.py:64-80`) repetem a mesma sequência: buscar a ordem ativa, buscar a ocorrência, auditar `ViaturaChegouAoLocal` e montar o evento. As cópias já divergem:

| Aspecto | GPS | Manual |
| :--- | :--- | :--- |
| Campo `origem` no **evento** de tempo real | ausente (só na auditoria) | `"manual"` |
| `distancia_metros` no evento | arredondada | `None` |
| Ordem ativa ausente | ignora em silêncio | `ConflitoError` |
| Fator de metros | literal `* 1000` (l.82) | — |
| Auditoria | opcional (`auditoria: PortaAuditoria \| None = None`) | obrigatória |

O consumidor (web e mobile) recebe o mesmo `tipo` com formatos diferentes, e qualquer ajuste futuro precisa ser feito nos dois lugares. Em padrões: `ConfirmarChegadaViatura` é um comando de alteração auditado escrito à mão, sem `ComandoAuditado` (P11), e muta a viatura **antes** de verificar a pré-condição "ordem ativa" (correto só porque a UoW desfaz; o padrão do projeto é validar antes de mutar).

### Severidade baixa

| ID | Achado | Local |
| :-- | :--- | :--- |
| N-30 | `CadastrarViatura` não publica evento: uma viatura nova só aparece no painel (web e mobile) depois de recarga, enquanto editar e excluir publicam. Os eventos de cadastro são montados no caso de uso com `tipo` em texto (`_evento("ViaturaCadastroAlterado", …)`), fora de `domain/viatura/eventos.py`, onde estão os demais eventos de viatura | `use_cases/viatura/gerir_viaturas.py:27-45`; `manter_cadastro.py:70,97,100-102` |
| N-31 | Constantes **configuráveis** do servidor copiadas como literais nos clientes: idade máxima da posição (`idadeMaximaPosicao = 60 s` no mobile × `telemetria_max_idade_segundos` em `settings.py:55`); raio de chegada de 50 m citado no mobile × `despacho_raio_chegada_metros`; limiar de criticidade (`LIMIAR_CRITICIDADE_24H = 3` no web × `>= 3` em `calcular_areas_risco.py`). Mudar o ambiente no servidor desalinha os clientes sem erro. O comentário de origem exigido pelo `AGENTS.md` existe no mobile, mas o valor é de ambiente, não regra fixa | `mobile/lib/features/painel/domain/viatura.dart:40`; `painel.dart:26`; `frontend/src/utils/manchas.ts:7` |
| N-32 | Painel do mobile: (a) recargas parciais disparadas por eventos rodam em paralelo sem descartar respostas antigas, e uma resposta lenta pode sobrescrever estado mais novo; (b) 2 blocos `on Object { return; }` (l.154 e l.165) engolem erros sem log; (c) tipos de evento como texto, com a mesma lista mantida à mão no backend (`audiencia.py`), no web e no mobile (P23/7.6) | `mobile/lib/features/painel/application/painel.dart:146-178` |
| N-33 | Formatação não uniforme: `ruff format --check` reformataria 399 de 464 arquivos do backend; o CI e o hook só rodam `ruff check`. Linhas de 150+ caracteres com várias atribuições por linha (ex.: construtores em `confirmar_chegada_viatura.py:49-50`) dificultam a revisão | `backend/` |

---

## 7. Código *hardcoded* e números mágicos

| Local | Valor fixo | Problema | Destino sugerido |
| :--- | :--- | :--- | :--- |
| `calcular_areas_risco.py:31,52,…` | `METROS_POR_KM` redefinido, `limit=500`, raios `1200`/`350`/`1500`/`150` m, limiares `>= 2`/`>= 3` | Heurística espalhada; constante duplicada | `ParametrosAreasRisco` (existe em `76eb2b3`) |
| `calcular_areas_risco.py` | `"Diversos"`, `"Zona Crítica {idx} — …"`, `"/painel"`, `"ALERTA_CRITICIDADE"`, `STATUS_ALERTA_EMITIDO = "EMITIDO"` | Texto de UI no backend; rota de frontend no caso de uso; tipo de evento como texto | Fábrica de notificações + `TipoEvento` |
| `buscar_conexoes.py:30-81` | `LIMITE_CANDIDATAS = 150`, 18 pesos/limiares, `METROS_POR_KM = 1000`, famílias criminais com sobreposição | Já mapeado no plano | `ParametrosMotorConexoes` (existe em `69e8d6c`) |
| `registrar_posicao_viatura.py:82` | `* 1000` | Fator de metros literal | `METROS_POR_KM` de `domain/shared/geo.py` |
| `domain/ocorrencia/entity.py:135` | `"0123456789abcdef"` | Alfabeto do hash repetido inline | Validação única de hash (N-27) |
| `emitir_alerta_vencimento.py:96,154,156,182,183,197,255-280` | `limit=500`, rótulos, `"DELEGADO"`, `"/medidas"`, `"MEDIDA_VENCIMENTO_ALERTA"`, HTML com estilos inline | Papel como texto; apresentação no caso de uso | `LIMITE_VARREDURA`, `Papel`, porta de e-mail (existe em `2ee24aa`) |
| `gerir_comunicacoes.py` / `interagencias_router.py` | `"MEDIA"`, `"PADRAO"`, `"Re: "` | Enums existentes não usados na borda | `Prioridade`, `NivelSigilo` |
| `despachar_viatura.py:124` | `500` | Limite sem nome | Constante comum de paginação |
| `simulador_telemetria.py` × `settings.py:62` | `passo_destino_metros=300.0` × `35.0` | Padrão em dois lugares, divergindo 8,5× | Só o `settings` |
| `settings.py:25` | `postgres:admin@localhost:5433` | Credencial de dev como padrão de código | `.env.example` |
| `ocorrencias_router.py:340`, `auditoria_router.py:112` | `datetime.now(UTC)` | Relógio fora da porta `Relogio` | `get_relogio()` |
| `domain/viatura/auditoria.py:12` | `ORIGEM_CHEGADA_MANUAL = "manual"` ao lado de origens livres da telemetria | Conjunto de origens não fechado (sem enum) | Enum de origem da posição/chegada |
| `mobile/.../viatura.dart:40`, `painel.dart:21,24,26` | `60 s`, `limiteOcorrenciasPainel = 200`, `5 s`, "50 m" | Espelhos de configuração do servidor (N-31) | Valor vindo da API ou documentado como regra fixa |
| `frontend/src/utils/manchas.ts:7` | `LIMIAR_CRITICIDADE_24H = 3` | Duplica a regra do backend | Campo `nivel` já devolvido pela API |
| `frontend/src/App.tsx`, `Sidebar.tsx`, `types/api.ts`, `InicioPage.tsx`, `ComunicacaoInteragenciasPage.tsx` | Listas de papéis literais | Cópias da matriz `Permissao` | Fonte única (§8.2) |
| `frontend/src` (≈45 textos) | placeholders, `title`, `aria-label` | Fora do i18n | `locales/pt` e `locales/en` |
| `docker-compose.yml:11` | `POSTGRES_PASSWORD: admin` em todas as interfaces | Aceitável só em dev | Variável + `127.0.0.1:` |

---

## 8. Inconsistências gerais

### 8.1 Código × regras do `AGENTS.md`

| Regra | Situação |
| :--- | :--- |
| "Use `Permissao`; não use tuplas de papéis nem `if ator.papel`" | 19 chamadas `exigir_papel(Papel.X)` (8 em casos de uso, 11 em routers) mais as 2 definições. O mobile precisou criar `registrarOcorrencia` e `revisarOcorrencia` em `permissao.dart`, permissões que **não existem** no catálogo do backend |
| "Toda mutação chama `self._tocar(instante)`" | Contornado em `medida_protetiva/entity.py:196-198` (N-03) e na posição GPS da viatura |
| Tipagem completa em código novo | N-16, N-20 |
| Métodos < 35 linhas | `CalcularAreasRisco.executar` (~85), `_processar_alerta_medida` (~80), `EnviarComunicacao`/`ResponderComunicacao` (~55), `montar_orquestrador_despacho` (~55) |
| Sem números mágicos | §7 |
| Conventional Commits; sem `--no-verify` | N-13 |
| Verificação obrigatória antes de concluir (§6) | `ruff` e `npm audit` vermelhos no commit integrado (N-01, N-25) |
| Só `di.py` instancia adapters | Respeitado |

### 8.2 Frontend × backend — matriz de permissões (inalterada)

| Tela | Frontend libera | Backend libera | Divergência |
| :--- | :--- | :--- | :--- |
| `/inqueritos` | Delegado, Supervisor | `CONSULTAR_INQUERITOS`: + **Operador** | Operador sem tela |
| `/laudos` | Delegado, Perito, Supervisor | `CONSULTAR_LAUDOS`: + **Operador**, **Agente** | Dois papéis sem tela |
| `/medidas` | Delegado, Supervisor, Agente | `CONSULTAR_MEDIDAS`: + **Operador**, **Escrivão** | Dois papéis sem tela |
| `/interagencias` | Delegado, Supervisor, Agente, Operador, **Perito** | `ENVIAR_OFICIO`: Delegado, Supervisor, **Escrivão**, Operador | Agente e Perito veem a tela e recebem 403; Escrivão, que pode, não vê |
| Escrivão | Nenhuma tela | Medidas e ofícios | N-06 |

O **mobile** continua sendo o modelo: `permissao.dart` espelha o catálogo (as quatro permissões do RF02 conferem com `permissoes.py:56-59`) e abas e rotas saem de uma só função (`app/guarda_rotas.dart`).

### 8.3 Documentação × código

| Documento | Afirmação | Realidade |
| :--- | :--- | :--- |
| `DOCUMENTACAO_DE_ENGENHARIA.md:921` | UC12 é rotina diária automática | Sem agendador (E-04) |
| `DOCUMENTACAO_DE_ENGENHARIA.md:939` | Alerta "exatamente uma vez" | Reenvio a cada 48 h e duplicidade concorrente (N-03) |
| `DOCUMENTACAO_DE_ENGENHARIA.md:91` | "Mensageria assíncrona" | Publicador em memória |
| `DOCUMENTACAO_DE_ENGENHARIA.md:543` | UC02 Exceção I: seleção manual por posição via rádio | O código chama a confirmação de chegada de "Exceção I" (N-28) |
| `domain/ocorrencia/status.py:78` | `EXCLUIDA` é terminal absoluto | Fora de `ESTADOS_TERMINAIS`; os "terminais" aceitam `ARQUIVAR` (E-10) |
| `README.md:47`, `AGENTS.md` | `jose` | PyJWT (`provedor_token_jwt.py`) |
| `README.md:162-165` | 1.081 testes; 16 Vitest em 5 arquivos; 39 Cypress em 8 specs | 1.214 + 13 E2E; 81 em 16 arquivos; 13 specs |
| `PLANO_REFATORACAO_2026-11.md:3,13-24,101` | Situação de 16/11; `TAMANHO_HASH_SHA256` concluído | Ondas 2 e 3 avançaram em 04/12; o item concluído regrediu a validação (N-27); itens "pendentes" estão no histórico (N-26) |
| `GUIA_REFATORACAO`, `ANALISE_..._POS_MERGE` | Estados de 09/11 e 16/11 | N-14 |
| `domain/shared/integridade.py` (*docstring*) | "Cada entidade mantém a própria validação" | Contraria o objetivo de regra única do plano |
| `.cursorrules`, `.github/copilot-instructions.md` | Stack | O Copilot não cita o mobile (H-06) |

### 8.4 Nomenclatura e contratos internos

- Tipos de evento em dois estilos: `PascalCase` (domínio) × `CAIXA_ALTA` (`ALERTA_CRITICIDADE`, `MEDIDA_VENCIMENTO_ALERTA`, `COMUNICACAO_INTERAGENCIAS_CRIADA`, `NOTIFICACAO_EMITIDA`). As listas são mantidas à mão em três bases de código (N-32).
- Um mesmo evento (`ViaturaChegouAoLocal`) com dois formatos de `dados` (N-29).
- `buscar_por_id` (7 portas) × `obter_por_id` (notificação e interagências).
- `atualizada_em` × `atualizado_em` (por isso o `CAMPO_ATUALIZACAO` com `setattr` dinâmico).
- `papel_destinatario` em `dados` na notificação e em `dados.dados` no alerta de criticidade (`audiencia.py`).
- Paginação: `Pagina*Schema` em 5 routers e `Pagina*Output` em 2 portas, sem tipo genérico.
- Dois modelos de "lida" para notificação: global (`marcar_lida`, na ciência de alerta) × por usuário (`registrar_leitura`).
- Validação de hash diferente por agregado (N-27).

---

## 9. Padrões de projeto: inventário, coerência e correção

**Legenda:** ✅ completo e correto · 🟡 parcial ou com falha de uso · ❌ ausente onde caberia. **Δ** compara com a 1ª rodada (↑ melhorou, ↓ piorou, = igual, novo).

### 9.1 Visão geral

| # | Padrão | Onde | Situação | Δ | Coerência / correção | O que falta |
| :-: | :--- | :--- | :-: | :-: | :--- | :--- |
| P01 | Arquitetura Hexagonal | backend | 🟡 | = | Contratos passam; 7 imports router→router; driven adapters em `inbound/` | Contrato `independence` entre routers; mover OSRM/resolvedor para `outbound/` |
| P02 | Composition Root / DI | `di.py` | 🟡 | = | Único ponto de instanciação; o provider novo (`get_confirmar_chegada_viatura`) segue o padrão | Parameter Object no lugar de tuplas/`**kw`; dividir por contexto (1.241 linhas) |
| P03 | Singleton preguiçoso thread-safe | `singleton.py` | ✅ | = | *Double-checked locking* correto | N-16 e N-01 |
| P04 | Repository | `persistence/*` | ✅ | = | Contratos honrados | Unificar `obter_por_id` |
| P05 | Unit of Work | porta + adapter | 🟡 | = | Obrigatória; `ConfirmarChegadaViatura` usa corretamente | Notificação do alerta de vencimento fora da UoW (E-02) |
| P06 | Optimistic Offline Lock | `Versionado` + base versionada | 🟡 | = | `chegar_ao_local` repetida vira `ConflitoError` sem nova versão — bom uso | Contornado em N-03; `FOR UPDATE` sem efeito no SQLite |
| P07 | Data Mapper (persistência) | `mappers/` | ✅ | = | — | — |
| P08 | Query Object | `_ocorrencia_queries.py` | 🟡 | = | Só ocorrência | Estender quando necessário |
| P09 | Template Method (gerador sequencial) | `geradores_sequenciais_sqlalchemy.py` | ✅ | = | — | — |
| P10 | Porta única de numeração | `gerador_numero_sequencial.py` | ✅ | = | — | Não recuperar a variante antiga apagada (N-26) |
| P11 | Template Method `ComandoAuditado` | `use_cases/_base.py` | 🟡 | ↓ | 13 adotantes, sequência correta | **Mais um** comando auditado à mão (`ConfirmarChegadaViatura`, N-29); sem variante de criação; I/O externo em `AnexarLaudo._aplicar` (N-04) |
| P12 | DTO nas portas de entrada | `ports/inbound/` | ✅ | = | `ConfirmarChegadaInput` segue o padrão | — |
| P13 | Mapper da aplicação | `_mapeadores.py` (7 pacotes) | ✅ | = | `_mapeadores` de usuário apagado (N-26) | Recuperar o de usuário |
| P14 | DTO genérico de paginação | routers + `services/*.ts` | ❌ | = | — | `Pagina[T]` / `Pagina<T>` |
| P15 | Policy / RBAC | `permissoes.py` | 🟡 | = | Catálogo correto | 19 `exigir_papel`; ações de Agente e Delegado sem permissão no catálogo (o mobile já as inventou) |
| P16 | Specification (posse da ocorrência) | ocorrência | ❌ | = | Regra copiada em 4 lugares | Especificação nomeada |
| P17 | State Machine declarativa | 4 de 5 agregados | 🟡 | = | `chegar_ao_local` usa a máquina da viatura | Laudo com `if status`; `ESTADOS_TERMINAIS` incoerente (E-10) |
| P18 | Mixin `Versionado` | 5 entidades | 🟡 | = | — | N-03 |
| P19 | Strategy | hash, roteador, resolvedor | 🟡 | = | Três aplicações corretas | Motor de conexões monolítico. **Implementação pronta no histórico** (`69e8d6c`) |
| P20 | Parameter Object | heurísticas | ❌ | = | `ParametrosTempoReal` no mobile é bom exemplo | `ParametrosMotorConexoes`/`ParametrosAreasRisco` **existem no histórico** (`69e8d6c`, `76eb2b3`) |
| P21 | Registry autorregistrável (auditoria) | `domain/auditoria/evento.py` | ✅ | = | `ViaturaChegouAoLocal` reaproveitado com `origem` | — |
| P22 | Factory Method | eventos, `Notificacao.criar`, `montar_*` | ✅ | = | — | Fábrica de notificações por tipo (7.4); eventos de cadastro de viatura fora de `eventos.py` (N-30) |
| P23 | Domain Events + Observer | `PublicadorEventos` + audiência | 🟡 | ↓ | Fan-out tolerante; audiência falha fechada | `TipoEvento`; evento com dois formatos (N-29); cadastro sem evento (N-30); Outbox |
| P24 | Null Object | publicador/auditoria opcionais | ❌ | = | `RegistrarPosicaoViatura` mantém `ordens`, `ocorrencias` e `auditoria` opcionais (`None`) | `PublicadorNulo`/dependências obrigatórias |
| P25 | Adapter (tecnologias externas) | SMTP, Argon2, JWT, HMAC, disco, OSRM | ✅ | = | — | Porta de e-mail do alerta (7.5, recuperável) |
| P26 | Exception Translation | `http/erros.py` | ✅ | = | Novas chaves `viatura.chegada_ja_registrada` e `viatura.sem_ordem_ativa` em pt e en | — |
| P27 | Middleware / Chain of Responsibility | `RequestIdMiddleware`, CORS | ✅ | = | — | — |
| P28 | Template Method para tarefas periódicas | simulador, gerador, orquestrador | ❌ | = | Contratos divergentes (`None` × `bool`) | `TarefaPeriodica` |
| P29 | Context Provider (React) | `useAuth`, `useTheme`, `useToast` | ✅ | = | — | — |
| P30 | Observer de tempo real (web) | `tempoRealService.ts` | 🟡 | = | Conexão única | *Polling* do sino e do contador |
| P31 | Service Layer + Interceptor | `services/*.ts` | ✅ | = | — | — |
| P32 | RBAC no frontend web | `App.tsx`, `Sidebar.tsx` | 🟡 | = | Divergência em 5 papéis | Fonte única |
| P33 | Container/Presentational + Hooks | páginas | 🟡 | = | — | Páginas de 740–1.362 linhas |
| P34 | Componente composto (`Modal`, `Select`) | `components/common` | 🟡 | = | — | `<Modal>` acessível único |
| P35 | Test Double + Contract Test | `tests/fakes/`, `contratos/` | 🟡 | = | Fakes de despacho atualizadas para a chegada manual | Sem contrato para notificação, interagências, usuário e ordem (N-15) |
| P36 | Value Object | `Coordenada` (✅), hash SHA-256 (`str`) | 🟡 | novo | `Coordenada` valida no construtor e concentra a distância | O hash é texto com validação divergente por agregado (N-27); CPF e protocolo também são `str` |
| M1 | Ports & Adapters no mobile | `features/*/{domain,application,data,presentation}` | ✅ | = | Nova feature `painel/` respeita as 4 camadas; `arquitetura_test.dart` atualizado | Executar a suíte |
| M2 | Composition Root no mobile | `lib/app/di.dart` | ✅ | = | Providers do painel e do tempo real ligados só ali | — |
| M3 | Policy no cliente (mobile) | `permissao.dart` + `guarda_rotas.dart` | ✅ | = | RF02 espelhado com os mesmos nomes do backend | Depende de P15 para as permissões do Agente/Delegado |
| M4 | Repository + Mapper (mobile) | `data/*_mapper.dart`, `repositorios_painel_http.dart` | ✅ | = | Falhas traduzidas por `comFalhasTraduzidas` | — |
| M5 | Design tokens (mobile) | `core/apresentacao/design/` | ✅ | = | Novas cores do painel na paleta; nenhum `Color(0x…)` nas telas | — |
| M6 | Observer + Retry com espera crescente (tempo real) | `conexao_tempo_real.dart` | ✅ | novo | Conexão única por sessão, *ping*, reconexão com esperas parametrizadas, sessão recusada (1008) encerra o login, aviso de reconexão para recarga por REST, mensagens malformadas ignoradas | — |
| M7 | Estado imutável + Notifier | `painel.dart` (`EstadoPainel.copiar`) | 🟡 | novo | Estado imutável com atualização por função | Recargas concorrentes sem ordem; erros engolidos (N-32) |

**Totais:** 21 ✅, 17 🟡, 5 ❌ (43 padrões).

### 9.2 Padrões com falha de implementação (não só incompletos)

1. **Optimistic Offline Lock contornado (P06/P18).** N-03 continua. Um teste de domínio que verifique o incremento de `versao` em todo método mutador das 5 entidades versionadas (ou que documente as exceções, como a posição GPS) fecharia a classe de defeito.
2. **Template Method com efeito externo no gancho (P11).** N-04 continua, e o padrão perde adesão: o único comando de alteração novo do período (`ConfirmarChegadaViatura`) foi escrito à mão, o que mostra que o template não cobre comandos que tocam mais de um agregado (viatura + ordem + ocorrência).
3. **Policy contornada (P15).** O mobile tornou o problema visível: para espelhar o backend, precisou inventar permissões (`registrarOcorrencia`, `revisarOcorrencia`) que no servidor são `exigir_papel`.
4. **Observer sem contrato de evento (P23).** O mesmo `tipo` com dois formatos de `dados` (N-29) e a falta de evento no cadastro (N-30) mostram que, sem um catálogo tipado de eventos de tempo real (como já existe para os de auditoria, P21), cada produtor decide o formato.
5. **Value Object ausente leva a regressão (P36).** Sem um tipo para o hash, a regra ficou em cada entidade e um merge apagou uma das cópias sem que nada falhasse (N-27).

### 9.3 Coerência entre padrões

- **Bons encaixes:** auditoria tipada + `ComandoAuditado` + UoW obrigatória fecham o RNF03 nos comandos de alteração. No mobile, M1–M6 formam um conjunto coerente e testável: a camada de aplicação depende só de portas, o tempo real é uma porta com adaptador WebSocket e as permissões vêm de uma fonte única.
- **Desencaixes:** a camada de aplicação tem três estilos de comando (template, à mão com UoW, consulta pura) e dois de autorização (`exigir` e `exigir_papel`). Os eventos de auditoria são um registro tipado, e os de tempo real são texto livre. O backend expõe configuração de ambiente que os clientes copiam como constante (N-31).

---

## 10. Pontos de melhoria

Recomendações sem código, agrupadas por tema. Entre parênteses, os achados que cada uma resolve.

### 10.1 Processo, CI e histórico
1. Pôr o CI verde: corrigir a ordem dos imports e atualizar a dependência vulnerável do roteador, avaliando à parte a versão maior do `i18next` (N-01, N-25).
2. Instalar o pre-commit em cada clone e alinhar o texto do hook ao `AGENTS.md` (N-13).
3. **Antes de reimplementar itens da Onda 2, inventariar e recuperar o que foi apagado** em `41ea95a`, revendo cada peça contra os padrões atuais (auditoria tipada, UoW obrigatória, DTOs). Registrar no plano o que foi recuperado e o que foi descartado (N-26).
4. Conferir todo merge contra os **dois** pais (arquivos apagados e testes removidos) e não usar commits de "sincronização" sem descrição de escopo (N-26, N-27, N-13).
5. `npm ci` sem *fallback*, `uv sync --locked`, auditoria de dependências Python, `.python-version`, Cypress no CI (N-12, H-04).
6. Decidir se `ruff format` passa a ser padrão; se sim, aplicar num commit isolado só de formatação (N-33).
7. Atualizar `PLANO_REFATORACAO` (cabeçalho, métricas, item do hash), `README` e `AGENTS.md`; marcar `GUIA_REFATORACAO` e a análise pós-merge como históricos, apontando para este documento (N-14).

### 10.2 Corretude e transação
8. Filtrar por estados visíveis e por janela **no SQL** antes de qualquer `LIMIT`, e ordenar por recência sempre que houver corte (E-01, N-02, T-07).
9. Toda mutação de entidade versionada passa por `_tocar`, com teste de domínio que garanta isso (N-03).
10. Efeitos externos (disco, e-mail) só depois da validação de domínio, com compensação se o commit falhar (E-05, E-06, N-04).
11. Isolar falhas por item na varredura de medidas e devolver o resultado parcial (N-07, N-08).
12. Restaurar a validação hexadecimal do hash do laudo e manter **uma** regra de formato de hash para todos os agregados, com teste que impeça nova divergência (N-27, P36).
13. Uma só rotina de domínio/aplicação para "registrar chegada ao local", usada pelo GPS e pela confirmação manual, com o mesmo formato de evento (N-29).

### 10.3 Segurança
14. Ciência de alerta: conferir tipo e destinatário e registrar leitura por usuário (S-01, E-07).
15. `X-Forwarded-For` da direita para a esquerda (S-02, N-05).
16. `ator.exigir` em todos os casos de uso de inteligência e alerta; permissão própria para áreas de risco (S-06, S-08).
17. Revalidar usuário ativo no *keep-alive* do WebSocket e filtrar eventos operacionais pela permissão de acompanhamento (S-05, N-10).
18. Departamento de origem derivado do cadastro ou validado pelo enum (S-07, N-09).
19. Expurgo no limitador, limite por conta e tempo constante no login (S-03, S-04).
20. `SecretStr` nos segredos; CSP restrita à origem da API (Q-14, S-09).

### 10.4 Arquitetura e padrões
21. Contratos novos no `import-linter`: routers independentes, `http` ↛ `simulador`, caso de uso ↛ outro pacote de caso de uso (A-07, P01).
22. Manchas criminais como serviço de domínio consumido pelos dois casos de uso (N-11, P19, P20 — recuperável de `76eb2b3`).
23. Catálogo tipado de eventos de tempo real (nome + formato de `dados`), usado pelo publicador e pela audiência, com o cadastro de viatura incluído (P23, 7.6, N-29, N-30, N-32).
24. Criar as permissões que faltam para Agente e Delegado e remover `exigir_papel` (P15, M3).
25. `di.py` dividido por contexto, com objetos de dependências nomeados (A-01, P02).
26. Valores de ambiente que os clientes precisam (idade máxima da posição, raio de chegada) vindos da API, ou o próprio estado calculado pelo servidor, em vez de constantes copiadas (N-31).

### 10.5 Frontend web e mobile
27. Matriz de telas derivada de fonte única, como já faz o mobile (F-01, N-06, P32).
28. Interface para a confirmação manual de chegada no painel (web e mobile) ou registro explícito de que é só API (N-28).
29. ESLint com regras de hooks no CI e no pre-commit (F-02, H-08).
30. Sino e contador por evento, sem *polling* (F-05, P30).
31. Quebra das páginas grandes e `<Modal>` acessível único (F-04, P33, P34).
32. Cypress para inquéritos, laudos, medidas e interagências (F-07).
33. Mobile: descartar respostas de recarga mais antigas que o estado atual e registrar em log os erros hoje engolidos (N-32); falhar de forma explícita em *release* sem `API_BASE_URL` (N-23).
34. Decidir sobre o UC12 (agendamento ou ajuste da documentação) — decisão da equipe, pois o `AGENTS.md` veda ampliar escopo sem aprovação (E-04).

---

## 11. O que falta fazer — backlog priorizado

Ordem que combina severidade, esforço e dependência. Toda correção de bug deve entrar com teste de regressão que falhe no código atual (regra do plano).

| Prioridade | Itens | Por quê | Esforço |
| :-: | :--- | :--- | :-: |
| **P0 — imediato** | N-01, N-25, N-13 | Os dois jobs principais do CI estão vermelhos | Mínimo |
| **P0′ — antes de qualquer refatoração da Onda 2** | N-26 (inventário e recuperação), N-27 | Evita reescrever o que existe e restaura um invariante perdido | Baixo |
| **P1 — segurança e dados errados** | S-01/E-07, N-05/S-02, E-01 + N-02, S-06, S-08 | IDOR, IP forjável na auditoria, dados incorretos no painel e no RF06 | Baixo, localizado |
| **P2 — integridade (RNF03)** | N-03, E-02, N-07, N-08, E-05 + N-04, E-06, E-11, N-29 | Alertas duplicados, eventos antes do commit, arquivos órfãos, evento em dois formatos | Baixo a médio |
| **P3 — acesso e uso** | F-01, N-06, 7.7/P32, N-28 | Usuários com permissão sem tela; recurso de backend sem cliente | Médio |
| **P4 — disponibilidade e requisito** | E-03, E-04 (decisão), S-03, S-04, S-05, N-10 | SMTP na requisição; UC12; memória do limitador; sessão WS | Médio |
| **P5 — prevenir reincidência** | P23 (catálogo de eventos), P15 (fim do `exigir_papel`), P11 (variante de criação e comandos multiagregado), P36, A-07, N-15, T-01 | Transformam classes de bug em erro de build ou de teste | Médio |
| **P6 — dívida estrutural** | Restante das Ondas 2–4 (§11.1), P14, P16, P17, P24, P28, P34, N-30, N-31, N-32 | Manutenibilidade | Alto, incremental |
| **P7 — higiene e documentação** | H-01 a H-08, N-12, N-14, N-16 a N-24, N-33, Q-05 a Q-14, 7.10, Wiki e diagramas (Onda 5) | Baixo risco | Baixo |

### 11.1 Pendências do plano de refatoração ainda abertas

Caixas não marcadas no `PLANO_REFATORACAO_2026-11.md`, com a indicação do que pode ser **recuperado** do histórico (N-26):

- **Onda 1:** enums em `departamento_origem` e `papel_destinatario`.
- **Onda 2:** motor de conexões no domínio com Strategy e `ParametrosMotorConexoes` (*recuperável*: `69e8d6c`, `4f33972`); revisão de `FAMILIAS_CRIMINAIS`; motivos estruturados; reuso de `normalizar_cpf`/`para_utc`; `ParametrosAreasRisco` e serviço de manchas (*recuperável*: `76eb2b3`); `METROS_POR_KM` nos usos e `LIMITE_VARREDURA` (*recuperável*: `e49cc8e`); validação única do hash (*recuperável*: `e49cc8e`; o item marcado como feito em `bc079fd` não basta); decomposição das funções longas; limpeza das portas.
- **Onda 3:** schemas HTTP sem import entre routers; `di.py` em providers; contratos novos do `import-linter`; projeção na exportação; `SecretStr`; simulador sem padrões duplicados; nome único do campo de atualização (com migração); porta de e-mail do alerta (*recuperável*: `2ee24aa`).
- **Onda 4:** `<TempoRealProvider>` com notificações por *push*; `<Modal>`, `<SeletorOcorrencia>`, `usePaginacao`; quebra das páginas; tipos centralizados; i18n e estilos; Cypress das telas que faltam.
- **Onda 5:** testes unitários de inquérito, laudo, medida, `linha_do_tempo`, `emitir_credencial_telemetria`; testes de caracterização apagados (*recuperáveis*); Wiki; diagramas; UC12–UC14 na documentação; marcar documentos históricos; reduzir regras de agentes a ponteiros.

### 11.2 Pendências do plano do mobile (`PLANO_MOBILE_2026-12.md`)

Entregue: F0 (fundação comum), F1 (painel tático), F2 (sugestões e despacho), F3 (sinal de GPS e modo lista), F4 (encerramento). Critérios de aceite ainda abertos:

- Terminal da viatura: o celular envia a posição com credencial de dispositivo, aparece no mapa da Central, recebe o aviso de despacho e muda para "No local" ao chegar. A confirmação manual de chegada (N-28) pode entrar aqui.
- Fila do Delegado com as abas do web, ocorrências novas ao vivo e sem "Devolver" para comunicação pública.
- Detalhe com integridade da narrativa e apreensões; Agente anexa e abre PDF.
- APK de *release* funcionando com o backend local (depende de N-23).
- `flutter analyze` e `flutter test` verdes (não verificável nesta máquina); README e ARQUITETURA do mobile atualizados.

---

## 12. Limitações desta revisão

1. **Nenhuma alteração** de código, teste, configuração ou lógica; nenhum *patch* foi produzido. Os comandos de verificação geraram só artefatos ignorados pelo Git (cache, `.coverage`).
2. **Mobile não executado:** sem SDK do Flutter, `dart format`, `flutter analyze` e `flutter test` não rodaram. O código novo do mobile foi lido nos pontos de risco (aplicação do painel, tempo real, repositórios HTTP, permissões, configuração, traduções — 249 chaves em pt e en, sem divergência), não tela por tela.
3. **Sem E2E, Cypress nem PostgreSQL real:** os 13 E2E foram pulados e as migrações não foram aplicadas contra o PostgreSQL 16. Achados de concorrência (N-03, N-32) são inferidos do código.
4. **Sem exploração ativa:** os achados de segurança vêm de leitura de código.
5. **`npm audit` é datado:** a lista de N-25 vale para a base de avisos de 07/12/2026. Não houve auditoria de dependências Python (`pip-audit` não está no projeto).
6. **Histórico Git:** a análise de N-26 compara a árvore de `70b4156` com os commits de origem. Ela não reconstrói a intenção de cada merge, e a recuperação de cada arquivo exige revisão humana.
7. **Cobertura por amostragem** nas páginas grandes do frontend (inalteradas desde a 1ª rodada), nas 19 migrações e nos diagramas UML.
8. **Sem decisões de escopo:** UC12 e a interface da chegada manual são apontados como divergência ou lacuna; decidir é papel da equipe (`AGENTS.md` §1).
9. Contagens por `grep` podem variar em ±1 conforme o critério de busca.
