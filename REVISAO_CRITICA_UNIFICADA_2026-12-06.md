# Revisão Crítica Unificada — SGOPI Sentinela (06/12/2026)

**Natureza do documento:** revisão estática e crítica, **somente leitura**. Nenhum código, teste, configuração, migração ou lógica do repositório foi alterado; este arquivo é o único artefato produzido. Não há trechos de implementação propostos: as recomendações descrevem *o quê* e *por quê*, não *como codificar*.

**Base analisada:** branch `matheus-Fastapi`, commit `b234a09` (merge da `dev` de 05/12/2026), árvore limpa.

**Documentos consolidados aqui:** este arquivo centraliza e atualiza os achados de todos os relatórios de análise e refatoração anteriores (lista completa na [§3](#3-documentos-consolidados)). Daqui em diante, ele é a fonte única do que foi encontrado, do que já foi feito e do que falta fazer. Os anteriores ficam como registro histórico.

Caminhos do backend são relativos a `backend/src/`; os do frontend, a `frontend/src/`; os do mobile, a `mobile/`.

---

## Sumário

1. [Método: a revisão em ciclos](#1-método-a-revisão-em-ciclos)
2. [Resumo executivo](#2-resumo-executivo)
3. [Documentos consolidados](#3-documentos-consolidados)
4. [O que já foi feito](#4-o-que-já-foi-feito)
5. [Rastreio dos achados anteriores no código atual](#5-rastreio-dos-achados-anteriores-no-código-atual)
6. [Achados novos desta revisão](#6-achados-novos-desta-revisão)
7. [Código *hardcoded* e números mágicos](#7-código-hardcoded-e-números-mágicos)
8. [Inconsistências gerais](#8-inconsistências-gerais)
9. [Padrões de projeto: inventário, coerência e correção](#9-padrões-de-projeto-inventário-coerência-e-correção)
10. [Pontos de melhoria](#10-pontos-de-melhoria)
11. [O que falta fazer — backlog priorizado](#11-o-que-falta-fazer--backlog-priorizado)
12. [Limitações desta revisão](#12-limitações-desta-revisão)

---

## 1. Método: a revisão em ciclos

A revisão foi feita em cinco ciclos, cada um alimentando o seguinte.

| Ciclo | Objetivo | O que foi feito |
| :-: | :--- | :--- |
| 1 | **Inventário** | Leitura do `AGENTS.md`, `README.md`, CI, `docker-compose.yml`, `.env.example`, hooks, regras de agentes e dos 14 documentos de `docs/`. Levantamento do histórico Git desde a última análise (lote de refatorações de 04/12 e merge `b234a09`). |
| 2 | **Verificação** | Cada achado da [`ANALISE_CRITICA_2026-11-08`](docs/implementacao/ANALISE_CRITICA_2026-11-08.md) e da [`ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16`](docs/implementacao/ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md) foi conferido no código atual e classificado como **Corrigido**, **Parcial** ou **Aberto** (§5). |
| 3 | **Varredura nova** | Leitura dos pontos de maior risco (casos de uso de inteligência, alerta de vencimento, interagências, laudo, evidência, autenticação, WebSocket, `di.py`, `singleton.py`, repositório versionado, routers, simulador) e varreduras por padrão em `backend/`, `frontend/` e `mobile/` (exceções amplas, `type: ignore`, relógio fora da porta, literais, limites, papéis à mão, estilos inline, *polling*, strings fixas). Resultado em §6–§8. |
| 4 | **Padrões de projeto** | Reavaliação dos 35 padrões do documento pós-merge, mais os do app mobile, quanto a existência, coerência e correção da implementação (§9). |
| 5 | **Consolidação** | Unificação de tudo neste arquivo, com backlog priorizado (§11). |

### 1.1 Verificações automáticas executadas (somente leitura)

| Verificação | Resultado |
| :--- | :--- |
| `lint-imports` (backend) | 4 contratos mantidos, 0 violações (318 arquivos, 1897 dependências) |
| `ruff check src tests` (backend) | **2 erros** (I001, imports desordenados) em `infrastructure/di.py` e `infrastructure/singleton.py` — **o job de backend do CI reprovaria** (ver N-01) |
| `pytest --cov` (backend, sem E2E) | **1190 passaram**, 13 pulados (E2E sem servidor), cobertura **98,04%** em `domain/` + `application/` |
| `tsc --noEmit` (frontend) | Sem erros |
| `vitest run` (frontend) | 16 arquivos, **81 testes**, todos passando |
| `dart format` / `flutter analyze` / `flutter test` (mobile) | **Não executados**: o SDK do Flutter não está instalado nesta máquina. O mobile foi revisado só por leitura. |

> Ambiente: o `uv run` local executou **Python 3.14.5**; o CI usa 3.13. Continua sem `.python-version` versionado (H-04).

**Leitura geral:** a suíte é ampla e verde, e a arquitetura hexagonal é respeitada pelo `import-linter`. Ainda assim, **quase todos os achados de severidade alta da análise de 08/11 continuam abertos**: são falhas de regra de negócio, transação e segurança que nenhum contrato ou teste atual detecta.

---

## 2. Resumo executivo

### 2.1 Placar dos achados anteriores (§5)

| Origem | Total rastreado | Corrigido | Parcial | Aberto |
| :--- | :-: | :-: | :-: | :-: |
| Erros de comportamento (E-01 a E-11) | 11 | 0 | 4 | 7 |
| Segurança (S-01 a S-10) | 10 | 0 | 1 | 9 |
| Arquitetura (A-01 a A-07) | 7 | 0 | 2 | 5 |
| Padrões recomendados (7.1 a 7.11) | 11 | 2 | 2 | 7 |
| Qualidade (Q-01 a Q-14, exceto Q-09 e Q-11) | 12 | 2 | 1 | 9 |
| Frontend (F-01 a F-10, exceto F-08 e F-09) | 8 | 0 | 4 | 4 |
| Testes (T-01 a T-07, exceto T-06) | 6 | 1 | 1 | 4 |
| Higiene (H-01 a H-08) | 8 | 0 | 0 | 8 |
| **Total** | **73** | **5** | **15** | **53** |

Cinco itens de legibilidade ou já superados (Q-09, Q-11, F-08, F-09 e T-06, este por a cobertura ter subido a 98%) não foram reavaliados.

O trabalho de novembro e dezembro concentrou-se, com bons resultados, em **estrutura** (permissões, auditoria tipada, máquina de estados, mappers, DTOs, `ComandoAuditado`, porta única de numeração, singletons). Os **defeitos funcionais e de segurança** apontados em 08/11 ficaram, em sua maioria, para trás.

### 2.2 Achados novos (§6)

| Severidade | Qtde | Destaques |
| :--- | :-: | :--- |
| **Alta** | 5 | CI quebrado por `ruff` (N-01); motor de conexões só avalia as 150 ocorrências **mais antigas** (N-02); alerta de vencimento grava sem incrementar a versão otimista (N-03); laudo grava PDF no disco **antes** de validar status dentro do `ComandoAuditado` (N-04); `X-Forwarded-For` ainda lido pela esquerda atrás de proxy confiável (N-05) |
| **Média** | 10 | Escrivão sem nenhuma tela no web (N-06); lote de alertas aborta no primeiro erro após e-mails já enviados (N-07); métrica `alertas_enviados` sempre infla (N-08); enum `DepartamentoSeguranca` existe e não é usado na validação (N-09); eventos operacionais (posição de viaturas) para qualquer papel (N-10); dependência de porta de entrada dentro de caso de uso (N-11); CI sem trava de lockfile (N-12); hook não instalado e convenção de commits ignorada (N-13); documentação de status desatualizada (N-14); contrato de repositório incompleto (N-15) |
| **Baixa** | 9 | Tipagem do `Singleton`, comando em arquivo de consulta, divisão por zero sem guarda no simulador, posição de viatura sem versão, numeração de ofício fora da UoW, etc. (N-16 a N-24) |

### 2.3 Padrões de projeto (§9)

40 padrões avaliados (35 do backend/frontend + 5 do mobile): **19 ✅ completos**, **16 🟡 parciais** e **5 ❌ ausentes onde caberiam**. Em relação ao retrato pós-merge de 16/11, **seis padrões evoluíram** (Unit of Work obrigatória, porta única de numeração, DTO nas portas, mappers da aplicação, Template Method de comando auditado e testes de contrato) e **quatro têm falha de uso, não só lacuna** (§9.2): controle otimista contornado no alerta de vencimento, `ComandoAuditado` com efeito externo em `AnexarLaudo`, catálogo de permissões contornado por `exigir_papel` e publicação de eventos com ordem manual.

---

## 3. Documentos consolidados

| Documento | Data | Conteúdo | Situação após esta revisão |
| :--- | :--- | :--- | :--- |
| [`docs/implementacao/ANALISE_CRITICA_2026-11-08.md`](docs/implementacao/ANALISE_CRITICA_2026-11-08.md) | 08/11 | 78 achados (E, S, A, Q, F, T, H) | **Histórico.** Status atualizado de cada item na §5 |
| [`docs/implementacao/ANALISE_PADROES_DE_PROJETO_2026-11-16.md`](docs/implementacao/ANALISE_PADROES_DE_PROJETO_2026-11-16.md) | 16/11 | Padrões na Onda 2 | **Histórico** (já marcado como substituído) |
| [`docs/implementacao/ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md`](docs/implementacao/ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md) | 16/11 | 35 padrões pós-merge + correção do P03 (Singleton) | **Desatualizado** em P05, P10, P11, P12, P13 (melhoraram em 04/12). Retrato atual na §9 |
| [`docs/implementacao/PLANO_REFATORACAO_2026-11.md`](docs/implementacao/PLANO_REFATORACAO_2026-11.md) | 06/11 → 04/12 | Ondas 0–5 com caixas de seleção | **Vigente como checklist**, mas cabeçalho ("Situação em 16/11") e tabela de métricas estão desatualizados (N-14). Itens pendentes consolidados na §11 |
| [`docs/RELATORIO_REFATORACAO_2026-11.md`](docs/RELATORIO_REFATORACAO_2026-11.md) | 16/11 | Relatório das Ondas 0 e 1 | Histórico (apresentação) |
| [`docs/RESUMO_CONTRIBUICOES_2026-11.md`](docs/RESUMO_CONTRIBUICOES_2026-11.md) | 16/11 | Auditoria tipada e paginação | Histórico; o item "Seletor de registros nos modais" segue pendente |
| [`docs/implementacao/GUIA_REFATORACAO_2026-11_EXPLICADO.md`](docs/implementacao/GUIA_REFATORACAO_2026-11_EXPLICADO.md) | 09/11 | Versão didática do plano | **Desatualizado** ("Ondas 0, 1 e 2 concluídas" em 09/11; a Onda 2 foi revertida no merge e refeita em 04/12) |
| [`docs/implementacao/RELATORIO_SEPARACAO_LISTA_DETALHE.md`](docs/implementacao/RELATORIO_SEPARACAO_LISTA_DETALHE.md) | 23/11 | Rotas de detalhe e portal responsivo | Histórico (entregue) |
| [`docs/implementacao/RELATORIO_CRUD_FROTA_GUSTAVO.md`](docs/implementacao/RELATORIO_CRUD_FROTA_GUSTAVO.md) | 16/11 | CRUD de frota e exclusão lógica | Histórico (entregue) |
| [`docs/implementacao/COMPLEMENTO-RF04-despacho-autoridade.md`](docs/implementacao/COMPLEMENTO-RF04-despacho-autoridade.md) | — | Despacho opcional na validação | Histórico (entregue) |
| [`docs/implementacao/CORRECAO_CONEXAO_BANCO_2026-10-05.md`](docs/implementacao/CORRECAO_CONEXAO_BANCO_2026-10-05.md) | 05/10 | Porta do banco local | Histórico |
| [`docs/implementacao/ETAPA-09-testes-e2e.md`](docs/implementacao/ETAPA-09-testes-e2e.md) | 14/09 | Testes E2E iniciais | Histórico (o plano pede marcá-lo como tal) |
| [`docs/PLANEJAMENTO_DESENVOLVIMENTO.md`](docs/PLANEJAMENTO_DESENVOLVIMENTO.md) | set/out | Sprints 2–5 | Histórico (o plano pede marcá-lo como tal) |
| [`docs/DOCUMENTACAO_DE_ENGENHARIA.md`](docs/DOCUMENTACAO_DE_ENGENHARIA.md) | — | Fonte da verdade | **Vigente**, com 5 divergências com o código (§8.3) |

---

## 4. O que já foi feito

Consolidado de todas as entregas registradas, com o commit de referência. O detalhe item a item está no plano de refatoração.

### 4.1 Onda 0 — Bugs e segurança (06–08/11) ✅

| Entrega | Commit |
| :--- | :--- |
| Sigilo de ofícios verificado na consulta e na resposta | `afe0f61` |
| Sigilo não vaza mais por notificações nem pelo WebSocket | `2cd61e6` |
| Frontend deixou de enviar `RESTRITO` (valor inexistente) | `8bc04d6` |
| Data operacional em `America/Sao_Paulo` nas medidas | `fe5dccc` |
| Filtro de ofícios no SQL (antes do `LIMIT`) | `afe0f61` |
| Numeração de ofícios por UPSERT | `17eda28` |
| Permissão de inquéritos unificada no backend (o frontend **não** foi alinhado — ver F-01) | `a93a08b` |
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
| Conexão WebSocket única compartilhada no frontend | (pré-merge, registrado no pós-merge P30) |

### 4.4 Lote de 04/12/2026 (integrado no merge `b234a09`)

| Entrega | Commit |
| :--- | :--- |
| `downgrade` da migração 0008 lê o nome real da FK; CI desce até `base` | `c9c6dd3`, `98493b0` |
| Fakes versionadas de inquérito, laudo e medida + contrato de concorrência estendido | `23799e8`, `d7e2278`, `0abac7d` |
| `obter_ou_falhar` genérico e `_comum.py` por pacote | `c13e007` … `b2ee260` |
| **`ComandoAuditado`** (Template Method) aplicado a 13 comandos: decisões do Delegado, arquivar/excluir, alterações de usuário, renovar/revogar medida, concluir inquérito, anexar laudo | `5a364cd` … `910937a` |
| `_mapeadores.py` em 7 pacotes (inquérito, medida, interagências, notificação, ocorrência, laudo, viatura) | `d311ea3`, `88c4bea` |
| Renovar/revogar medida devolvem `alerta_vencimento_enviado_em` | `834b0f8` |
| `chave` i18n nos erros de alerta, ofício e medida | `4e85be5` |
| Sufixo `UseCase` removido | `7ebb581` |
| **UoW obrigatória** em notificação, interagências, inteligência e alerta; fim de `transacao.py` | `6287df0` |
| DTOs de saída nas portas de notificações, ofícios, áreas de risco/alertas e alerta de vencimento | `0c1b6fc`, `431383c`, `780f84c`, `b481a0b` |
| 36 traduções de erro + teste AST de cobertura de chaves | `c45a35d`, `4e7d74b` |

### 4.5 Lote de 05/12/2026

| Entrega | Commit |
| :--- | :--- |
| **Singleton preguiçoso e thread-safe** (`infrastructure/singleton.py`), registro `SINGLETONS` e encerramento no `lifespan` | `ae9908c` |
| App mobile Flutter (Agente e Delegado) com arquitetura hexagonal e teste de arquitetura | `0ffaf1c` (via merge) |

---

## 5. Rastreio dos achados anteriores no código atual

**Legenda:** ✅ Corrigido · 🟡 Parcial · ❌ Aberto. A coluna "Evidência" aponta onde o estado atual foi conferido.

### 5.1 Erros e falhas de comportamento

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| E-01 | Manchas criminais contam `EXCLUIDA`/`REJEITADA`/`ARQUIVADA`; janela de dias aplicada em Python depois do `LIMIT 500`; usa `criada_em` em vez de `data_hora_fato`; agrupamento guloso dependente da ordem | ❌ | `application/use_cases/inteligencia/calcular_areas_risco.py:52-89`: filtro sem `status`, `limit=500`, `o.criada_em >= limite_dias` em Python. Contraste: `indicadores_sqlalchemy.py:58` já exclui `EXCLUIDA` |
| E-02 | Alerta de vencimento: evento publicado antes do commit, notificação fora da transação, sem `ator.exigir`, modo manual sem guarda, varredura truncada em 500 | 🟡 | Melhorou: medida + auditoria agora no mesmo commit (`_persistir_alerta`, l.135-139); DTO de saída. Continua: `salvar(notif)` fora da UoW (l.192), `publicar` antes do commit (l.195-207), sem `ator.exigir`, modo manual não chama `precisa_alerta` (l.75-85), `limit=500` (l.96) |
| E-03 | SMTP síncrono dentro da requisição HTTP | ❌ | O lote envia um e-mail por medida, em sequência, dentro de `POST /v1/medidas/verificar-vencimentos` |
| E-04 | UC12 documentado como rotina diária automática, implementado como botão | ❌ | Nenhum agendador; `MODO_LOTE = "automatico_lote"` rotula como automático algo disparado por usuário |
| E-05 | Laudo: `perito_id` sobrescrito por quem anexa; arquivo gravado antes de validar; só extensão `.pdf`; status sem máquina de estados | 🟡 | Melhorou: agora dentro de `ComandoAuditado`, com UoW. Continua: `perito_id=ator.id` (`anexar_laudo.py:64`), `armazenamento.salvar` (l.62) **antes** de `anexar_laudo_concluido` validar status (`domain/laudo/entity.py:129`), validação só por extensão (l.30), `if self.status not in (...)` |
| E-06 | Evidência: arquivo órfão se o commit falhar | ❌ | `anexar_evidencia.py:91` grava no disco dentro da UoW e antes de `adicionar_evidencia`/commit; sem compensação |
| E-07 | Ciência de alerta marca qualquer notificação como lida para todos; não confere o tipo | ❌ | `calcular_areas_risco.py:206-223`: `notif.marcar_lida` + `salvar` (estado global); sem checar `TipoNotificacao.ALERTA_CRITICIDADE`; leitura fora da UoW |
| E-08 | `ResponderComunicacaoInteragencias` não publica evento | ❌ | `gerir_comunicacoes.py:178-251`: recebe `publicador_eventos` e nunca usa |
| E-09 | Alerta de criticidade aceita carga livre e não chama `ator.exigir` | 🟡 | Entrada agora tipada (`AlertaCriticidadeInput`) e papel/nível validados por enum na borda. Continua sem `ator.exigir(Permissao.EMITIR_ALERTA_TATICO)` no caso de uso |
| E-10 | `ARQUIVAR`/`EXCLUIR` fora da tabela de transições; `EXCLUIDA` "terminal absoluto" fora de `ESTADOS_TERMINAIS` | 🟡 | As duas operações agora entram em `TRANSICOES` (`domain/ocorrencia/status.py:81-82`), mas derivadas de conjuntos paralelos; `ESTADOS_TERMINAIS` (l.50) segue sem `EXCLUIDA` |
| E-11 | `assert` em fluxo de produção | ❌ | `application/use_cases/auth/autenticar_usuario.py:72` |

### 5.2 Segurança e LGPD

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| S-01 | IDOR na ciência de alerta (sem `destinada_a`) | ❌ | `ConfirmarCienciaAlerta` não chama `notif.destinada_a(...)`; `MarcarNotificacaoLida` chama (`gerir_notificacoes.py:62`) |
| S-02 | `X-Forwarded-For` lido pela esquerda | 🟡 | Agora só é aceito se a conexão vier de `proxies_confiaveis` (`deps.py:46`) — mitigação real. Mas continua usando o **primeiro** valor (`split(",")[0]`), que é controlado pelo cliente mesmo atrás do proxy confiável (N-05) |
| S-03 | Limitador em memória sem expurgo; sem limite por conta | ❌ | `limitador_em_memoria.py:35-42`: chaves abaixo do máximo nunca são removidas |
| S-04 | Enumeração de login por tempo de resposta | ❌ | `_motivo_falha` retorna antes do Argon2 para login inexistente/inativo (`autenticar_usuario.py:85-91`) |
| S-05 | WebSocket mantém usuário desativado conectado | ❌ | `tempo_real_router.py:62-66`: no *keep-alive* só a expiração do token é reavaliada |
| S-06 | `GET /areas-risco` para qualquer autenticado, sem `Permissao` | ❌ | `inteligencia_router.py:84-92` usa `ator_atual`; o caso de uso nem recebe `ator` |
| S-07 | `departamento_origem` declarado pelo cliente | ❌ | `interagencias_router.py:58,68` (`str` livre); o domínio só exige texto não vazio (ver N-09) |
| S-08 | Casos de uso sem defesa em profundidade | ❌ | Sem `ator.exigir`: `EmitirAlertaVencimentoMedida`, `EmitirAlertaCriticidade`, `ConfirmarCienciaAlerta`; `CalcularAreasRisco` sem `ator` |
| S-09 | CSP com `ws:`/`wss:` genéricos | ❌ | `frontend/vite.config.ts:18` |
| S-10 | PAT por `--token`; Postgres `admin` exposto; JWT sem `iss`/`aud`; estado em processo sem trava de *workers* | ❌ | `scripts/cadastrar_issues_github.py:5`; `docker-compose.yml:11-15` |

### 5.3 Arquitetura e acoplamento

| ID | Achado (resumo) | Estado | Evidência atual |
| :-- | :--- | :-: | :--- |
| A-01 | `di.py` *God Module* com efeitos no import | 🟡 | Singletons agora preguiçosos (`ae9908c`). Continua com **1226 linhas**, tuplas posicionais (`_deps_revisao -> tuple`, `*deps` em 13 fábricas) e `**kw` sem tipo nas fábricas `montar_*`. `infrastructure/database/connection.py` ainda cria o engine no import |
| A-02 | *Driven adapters* (OSRM, resolvedor) em `adapters/inbound/simulador` | ❌ | `adapters/inbound/simulador/roteador.py`, `resolvedor_destino.py` |
| A-03 | Dois mecanismos para o destino da viatura | ❌ | `di.py:688-705`: `destino_de` dentro de `contexto()` **e** `ResolvedorDestinoSessao(contexto_destinos)` |
| A-04 | Regra de negócio na borda HTTP | ❌ | `viaturas_router.py:197-226` (flag do orquestrador, bloqueio em produção, `dict` de status); limite de upload em `laudos_router.py:163-167` e `evidencias_router.py:41` |
| A-05 | Casos de uso importando outros pacotes | 🟡 | Reduzido a helpers (`_comum`, `_mapeadores`), mas `despacho/` ainda importa 6 símbolos de `ocorrencia/` e `viatura/` |
| A-06 | Laudo usa armazenamento e limite de evidência | ❌ | `get_armazenamento_arquivos` e `settings.evidencias_tamanho_maximo_bytes` compartilhados |
| A-07 | Contratos do `import-linter` ausentes | ❌ | Continuam 4 contratos; nenhum para routers ↛ routers (7 imports laterais), `http` ↛ `simulador`, use case ↛ outro pacote |

### 5.4 Padrões recomendados em 08/11

| ID | Recomendação | Estado | Observação |
| :-- | :--- | :-: | :--- |
| 7.1 | Parameter Object / Provider no composition root | 🟡 | Singletons resolvidos; tuplas, `**kw` e provider morto (`get_criar_notificacao`, sem nenhum router) permanecem; `montar_orquestrador_despacho` cria 3 instâncias de `OcorrenciaRepositorioSQLAlchemy` e 3 de `ViaturaRepositorioSQLAlchemy` na mesma sessão |
| 7.2 | Template Method + Null Object nos casos de uso | 🟡 | `ComandoAuditado` existe (13 adotantes); UoW obrigatória; `hasattr(ator.papel, "value")` removido. Falta o Null Object do publicador (ver P24) |
| 7.3 | Publicar só após commit (Outbox) | ❌ | Garantia continua manual; o alerta de vencimento ainda publica antes |
| 7.4 | Fábrica de notificações | ❌ | `Notificacao.criar(...)` montado à mão em 5 lugares, com rotas `/painel`, `/medidas`, `/interagencias?oficio=` literais |
| 7.5 | Template de e-mail fora do caso de uso | ❌ | ~25 linhas de HTML com estilos inline em `emitir_alerta_vencimento.py:255-280` |
| 7.6 | `TipoEvento` Enum + registro de audiência | ❌ | Tipos como texto em 3 casos de uso e em `audiencia.py` (P23) |
| 7.7 | Fonte única de permissões no frontend | ❌ | Ver F-01 |
| 7.8 | Geradores de número unificados | ✅ | `3f339c9` … `5af0841` |
| 7.9 | Data Mapper + repositório versionado | ✅ | `2f436f3` … `2f35ccc` |
| 7.10 | Scripts de cadastro de issues | ❌ | 3 scripts (1357 linhas) com lógica repetida em `scripts/` |
| 7.11 | Escala de prioridade única incluindo notificação | ❌ | `PrioridadeNotificacao`, `NivelCriticidadeAlerta` e `Prioridade` convivem |

### 5.5 Qualidade de código

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| Q-01 | Casos de uso devolvendo `dict` | ✅ | DTOs em todas as portas citadas (`780f84c`, `b481a0b`) |
| Q-02 | `CalcularAreasRisco.executar` longo, `list[list]`, números soltos | ❌ | ~85 linhas, 4 níveis de aninhamento, `list[list]` (l.65) |
| Q-03 | `_processar_alerta_medida` com muitas responsabilidades | 🟡 | Extraídos `_enviar_email` e `_persistir_alerta`; o método ainda tem ~80 linhas |
| Q-04 | `METROS_POR_KM` redefinido | ❌ | Existe em `domain/shared/geo.py`, mas é redefinido em `calcular_areas_risco.py:31` e `buscar_conexoes.py:53` |
| Q-05 | `except Exception` amplo; um com `pass` sem log | ❌ | 19 ocorrências; `gerenciador_conexoes.py:66` engole sem log |
| Q-06 | `type: ignore[arg-type]` ao passar `WebSocket` como `Request` | ❌ | `tempo_real_router.py:52` |
| Q-07 | `type: ignore[union-attr]` no serviço de proximidade | ❌ | `domain/despacho/servico_proximidade.py:27` |
| Q-08 | Limites de paginação sem padrão | ❌ | `max(1, min(limit, 500))` em `despachar_viatura.py:125`, `LIMITE_MAXIMO = 200` em ocorrências |
| Q-10 | `DespacharViatura` sem `exigir_despachavel` | ✅ | `despachar_viatura.py:61` |
| Q-12 | Comentários com referência a *tickets* sem link | ❌ | "N12", "iss. 62/63", "Ajuste 8", "Sugestão #7", "issue #54", "DIV-23" em `di.py`, `main.py`, `settings.py`, `repositorio_ocorrencia.py`, `.env.example` |
| Q-13 | Validador do `Settings` muta o segredo | ❌ | `settings.py:114-115` |
| Q-14 | Segredos sem `SecretStr` | ❌ | `jwt_secret_key`, `smtp_senha`, `telemetria_segredo_dispositivos` |

(Q-09 e Q-11 não foram reavaliados por serem de legibilidade sem impacto.)

### 5.6 Frontend

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| F-01 | Rotas e menu divergem do backend; matriz duplicada | ❌ | Ver tabela em §8.2. `App.tsx:61-74` e `Sidebar.tsx:230-241` continuam cópias |
| F-02 | Sem ESLint | ❌ | Nenhum `eslint.config.*`; 2 `eslint-disable` órfãos |
| F-03 | Estilos inline | 🟡 | 707 → **686** `style={{` |
| F-04 | Páginas gigantes | ❌ | `InqueritosPage` 1362, `MedidasProtetivasPage` 998, `TrilhaAuditoriaPage` 900, `ComunicacaoInteragenciasPage` 816, `OcorrenciaDetalhe` 763, `PainelTaticoPage` 740 |
| F-05 | Múltiplas conexões WS + *polling* | 🟡 | Conexão única compartilhada; *polling* de 15 s (`useNotificacoes.ts:6`) e 30 s (`Sidebar.tsx:221`) continuam |
| F-06 | Tipos espalhados em serviços | 🟡 | `Pagina<T>` existe (`types/api.ts:118`), mas `PaginaNotificacoes`, `PaginaLaudos`, `PaginaInqueritos`, `PaginaMedidas` e `PaginaAuditoria` ainda são redeclarados |
| F-07 | Cobertura de testes mínima | 🟡 | 16 → **81** testes Vitest (16 arquivos, inclusive componentes do painel e serviço de tempo real). Cypress com 13 specs, **nenhum** para inquéritos, laudos, medidas e interagências |
| F-10 | CSP genérica | ❌ | = S-09 |

(F-08 e F-09 não foram reavaliados.)

### 5.7 Testes

| ID | Achado | Estado | Observação |
| :-- | :--- | :-: | :--- |
| T-01 | Sem testes de regressão para E-01, E-02, E-05, E-07, S-01, S-02 | ❌ | Os bugs continuam e nenhum teste os acusa |
| T-02 | `CriarNotificacao` testado sem UoW | ✅ | `test_gerir_notificacoes.py:86` passa `UnidadeDeTrabalhoFake()` |
| T-03 | Fakes fora de `tests/fakes/` | 🟡 | Ainda **24 classes fake locais em 14 arquivos** |
| T-04 | Cobertura só de `domain/` + `application/` | ❌ | `adapters/` (onde estão S-02, S-03, A-04) fora do relatório |
| T-05 | E2E pulados localmente | ❌ | 13 pulados sem servidor |
| T-07 | Sem teste de volume (> 500 medidas) | ❌ | — |

### 5.8 Build, dependências e higiene

| ID | Achado | Estado |
| :-- | :--- | :-: |
| H-01 | `backend/package-lock.json` vazio versionado | ❌ |
| H-02 | `.gitignore` ignora `*.lock` (afeta `uv.lock` e `pubspec.lock`, versionados à força) | ❌ |
| H-03 | `httpx2` ao lado de `httpx` sem justificativa de procedência | ❌ |
| H-04 | Sem `.python-version` (local 3.14.5 × CI 3.13) | ❌ |
| H-05 | Versão da API `0.2.0` (`main.py:50`) × projeto `0.1.0` (`pyproject.toml`) | ❌ |
| H-06 | `.cursorrules` e `copilot-instructions.md` repetem o `AGENTS.md` (e **não mencionam o mobile**) | ❌ |
| H-07 | `UP042` ignorado (`(str, Enum)` em vez de `StrEnum`) | ❌ |
| H-08 | Pre-commit e CI sem ESLint | ❌ |

---

## 6. Achados novos desta revisão

### Severidade alta

#### N-01 · O CI do backend reprova no estado atual da branch
`uv tool run ruff check src tests` acusa **I001** (imports desordenados) em `infrastructure/di.py:8` e `infrastructure/singleton.py:1`, introduzidos no commit `ae9908c`. O CI roda o `ruff` antes dos testes, então o job "Backend — Arquitetura Hexagonal & Testes" falha nesta branch. A seção 14 da análise pós-merge registra "`scripts/verificar.sh` completo verde", o que não corresponde ao commit publicado. Causa provável: o pre-commit não está instalado neste clone (`git config core.hooksPath` vazio; ver N-13).

#### N-02 · O motor de conexões só avalia as 150 ocorrências validadas **mais antigas**
`application/use_cases/inquerito/buscar_conexoes.py:381-383` lista candidatas com `FiltroOcorrencias(status=(VALIDADA,), limit=150, offset=0)`. O padrão do filtro é `mais_recentes_primeiro=False` (`ports/outbound/repositorio_ocorrencia.py:24`), ou seja, **ordem crescente de criação**. Com mais de 150 ocorrências validadas sem inquérito, as mais recentes — justamente as mais relevantes para um inquérito novo — nunca são consideradas, sem aviso. É a mesma classe de defeito de E-01 (corte por `LIMIT` antes do critério de negócio). Agravante: o motor consome as áreas de risco de E-01, então também pontua por manchas que incluem ocorrências excluídas.

#### N-03 · O alerta de vencimento grava a medida sem incrementar a versão otimista
`domain/medida_protetiva/entity.py:196-198`: `marcar_alerta_vencimento_enviado` atribui `alerta_vencimento_enviado_em` e `atualizada_em` diretamente, **sem `_tocar()`**, contrariando a regra do `AGENTS.md` ("toda mutação chama `self._tocar(instante)`"). Consequência no repositório versionado (`persistence/_concorrencia.py:62-64`): a versão no banco não muda, então duas varreduras concorrentes (dois cliques, ou uma varredura e um alerta manual) passam pela checagem e **enviam o mesmo alerta duas vezes**, sem `ConflitoError`. Isso contradiz a regra "alerta emitido exatamente uma vez" (`DOCUMENTACAO_DE_ENGENHARIA.md:939`). A mesma atribuição direta existe em `domain/viatura/entity.py:126` (posição GPS) — ali provavelmente intencional, para a telemetria de 1 Hz não conflitar com mudanças de situação, mas sem comentário que registre a decisão.

#### N-04 · `AnexarLaudo` usa o `ComandoAuditado` de forma que viola a própria intenção do template
O template promete que "qualquer falha desfaz o conjunto" (`application/use_cases/_base.py:20-23`). Em `AnexarLaudo._aplicar` (`anexar_laudo.py:58-71`), o PDF é gravado no armazenamento **antes** de a entidade validar o status e o tamanho das conclusões. Gravação em disco não participa da transação: uma tentativa de anexar a laudo já concluído, ou um conflito de versão no `_salvar`, desfaz o banco e deixa o arquivo órfão. O gancho `_aplicar` deveria ser puro em relação a efeitos externos; o efeito externo precisaria de um gancho pós-validação ou de compensação. (Complementa E-05/E-06.)

#### N-05 · `X-Forwarded-For` continua forjável atrás do proxy confiável
A correção de S-02 restringiu a leitura do cabeçalho a conexões vindas de `proxies_confiaveis` (padrão `127.0.0.1`, `::1`). Porém o IP escolhido continua sendo o **primeiro** da lista (`deps.py:47`). Proxies reversos acrescentam o IP real ao **fim**; o primeiro valor é o que o cliente enviou. Atrás de qualquer proxy confiável (inclusive o proxy de desenvolvimento do Vite em `localhost`), o cliente ainda escolhe o IP que entra nos limitadores de login/registro/consulta e na auditoria (RNF03). O correto é percorrer da direita para a esquerda descartando os proxies confiáveis.

### Severidade média

#### N-06 · O papel Escrivão não tem nenhuma tela no frontend web
Nenhuma rota de `App.tsx:61-74` nem item do `Sidebar.tsx` inclui `ESCRIVAO`. No backend, o Escrivão tem `CONSULTAR_MEDIDAS` e `ENVIAR_OFICIO` (`domain/usuario/permissoes.py:65,69`). Há ainda uma contradição interna: `ComunicacaoInteragenciasPage.tsx:36` calcula `podeDespachar` incluindo `ESCRIVAO`, mas a rota que leva a essa página o exclui — código que nunca roda para esse papel. Um Escrivão autenticado só vê `/inicio`. O app mobile também não atende o papel (só Agente e Delegado, por escopo declarado).

#### N-07 · A varredura em lote de alertas aborta no primeiro erro, depois de e-mails já enviados
Em `EmitirAlertaVencimentoMedida.executar` (`emitir_alerta_vencimento.py:100-111`), cada medida é processada em sequência e não há isolamento de falha por item. Um `ConflitoError` ou erro de banco na medida *k* interrompe o laço e devolve 4xx/5xx ao usuário, embora as medidas 1…*k-1* já tenham recebido e-mail e notificação. O resultado devolvido não informa o que foi feito, e a nova tentativa reenvia para quem já recebeu (agravado por N-03).

#### N-08 · `alertas_enviados` sempre conta todas as medidas processadas
`_alertou` (`emitir_alerta_vencimento.py:224-225`) considera alertado quem teve e-mail enviado **ou** notificação gerada, e `notificacao_gerada` é sempre `True` (l.220). A métrica devolvida ao painel é, portanto, igual ao número de medidas processadas, mesmo quando nenhum e-mail saiu — o indicador não distingue sucesso de falha de envio.

#### N-09 · `DepartamentoSeguranca` existe, mas não valida a entrada
`domain/interagencias/entity.py:25` define o enum dos departamentos, e o router expõe a lista (`interagencias_router.py:75+`). Mesmo assim, `departamento_origem` é `str` livre no request (l.58, 68) e o domínio só exige texto não vazio e aplica `upper()` (l.107, 131). Qualquer valor é aceito e propagado para notificações e respostas (reforça S-07). O `exigir_texto` da l.107 também não recebe `chave`, então a mensagem não é traduzível.

#### N-10 · Eventos operacionais chegam a todos os papéis autenticados
`adapters/inbound/websocket/audiencia.py:21-38,77-79`: posições de viatura, situação, despacho e mudanças de status de ocorrência são entregues a **qualquer** sessão, inclusive Perito e Escrivão, que pela matriz REST não têm acesso ao painel tático (`ACOMPANHAR_ATENDIMENTO` = Operador, Supervisor, Delegado). O comentário do módulo justifica que esses eventos "só carregam ids, status e posições", mas a posição em tempo real da frota é dado operacional sensível; o princípio do menor privilégio (RNF02) sugere filtrar pela mesma permissão do REST.

#### N-11 · Caso de uso depende da porta de **entrada** de outro caso de uso
`BuscarConexoesOcorrencia` recebe `InterfaceCalcularAreasRisco` (`buscar_conexoes.py:367-370`), uma porta inbound. Portas de entrada são contratos para os *driving adapters*; quando um caso de uso as consome, a orquestração passa a ser encadeamento de casos de uso e as regras de E-01 (status, limite, janela) vazam silenciosamente para o RF06. O cálculo de manchas deveria ser um serviço de domínio compartilhado (P19/P20).

#### N-12 · O CI não trava as dependências
- Frontend: `npm ci || npm install` (`.github/workflows/ci.yml`) — se o `package-lock.json` divergir, o `npm install` regenera e o build passa com versões não auditadas, anulando o propósito do lockfile e do `npm audit`.
- Backend: `uv sync` sem `--locked`/`--frozen`; um `uv.lock` desatualizado é corrigido em silêncio.
- Sem auditoria de dependências Python (`pip-audit` ou equivalente), só a do npm.
- Cypress (13 specs) não roda no CI.

#### N-13 · Pre-commit não instalado e convenção de commits ignorada
- `git config core.hooksPath` está vazio neste clone: o hook versionado em `.githooks/` não roda (o que explica N-01).
- O próprio hook ensina "Emergência: `git commit --no-verify`", enquanto o `AGENTS.md` §6 diz "Não o contorne com `--no-verify`".
- **42 commits** do histórico fogem do Conventional Commits exigido pelo `AGENTS.md` §8, incluindo os dois mais recentes (`[feat] - envio modificações`, `[feat] - sincronização repositório`).

#### N-14 · Documentação de estado desatualizada
- `PLANO_REFATORACAO_2026-11.md:3` diz "Situação em 16/11/2026 … Ondas 2, 4 e 5 pendentes", mas a Onda 2 tem quase todos os itens marcados em 04/12. A tabela de métricas (l.13-24) mostra 1065 testes e 96,9% (hoje: 1190 e 98,04%) e `di.py` com 1176 linhas (hoje 1226).
- `ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md` afirma que `ComandoAuditado` "foi removido", que voltaram 6 portas de numeração e que 4 casos de uso aceitam `uow=None` — tudo revertido em 04/12.
- `README.md:162` fala em "1081 testes"; `README.md:47` cita `jose` (a lib é PyJWT); `AGENTS.md:56` proíbe "Jose" no domínio, mas o contrato do `import-linter` proíbe `jwt`.
- `GUIA_REFATORACAO_2026-11_EXPLICADO.md` descreve a Onda 2 como concluída em 09/11.

#### N-15 · Testes de contrato não cobrem todos os repositórios
`tests/integration/contratos/` cobre auditoria, ocorrência, viatura, inquérito, laudo e medida. **Notificação, interagências, usuário e ordem de despacho** não têm a bateria fake × SQLAlchemy. Justamente notificação e interagências usam o nome divergente `obter_por_id` (P04), e foi essa divergência que causou erros no merge de 16/11.

### Severidade baixa

| ID | Achado | Local |
| :-- | :--- | :--- |
| N-16 | `Singleton.__call__` anuncia `-> T` mas devolve `self._instancia: T \| None`; arquivo sem *docstring* de módulo (padrão do resto do código) | `infrastructure/singleton.py:11,15-21` |
| N-17 | O comando `ConcluirInquerito` mora em `consultar_inqueritos.py` (arquivo de consulta), o que contraria o SRP por arquivo seguido nos demais pacotes | `application/use_cases/inquerito/consultar_inqueritos.py:72` |
| N-18 | Uma das três fórmulas de deslocamento do simulador divide por `cos(latitude)` sem o piso `max(..., 1e-6)` usado nas outras duas | `adapters/inbound/simulador/simulador_telemetria.py:290` × `:248`, `:282` |
| N-19 | Número de ofício gerado **fora** da UoW na resposta: falha posterior consome o número (lacuna na sequência oficial) | `gerir_comunicacoes.py:217` |
| N-20 | Tipagem incompleta em código recente: `exigir_papel`/`exigir_permissao` sem tipo de retorno; `registrar_posicao` sem retorno; `-> dict` nos 3 endpoints do simulador; `montar_*(**kw)` sem tipo; `contexto() -> AsyncIterator[tuple]` | `deps.py:98,103`; `viaturas_router.py:155,190-226`; `di.py:678,731,789` |
| N-21 | `ConfirmarCienciaAlerta` lê a notificação fora da UoW e converte o id dentro do caso de uso (o router recebe `alerta_id: str` em vez de `UUID`) | `calcular_areas_risco.py:206-214`; `inteligencia_router.py:115` |
| N-22 | Provider morto: `get_criar_notificacao` não é usado por nenhum router (só testes instanciam o caso de uso) | `infrastructure/di.py:1069-1075` |
| N-23 | Mobile: URL padrão `http://10.0.2.2:8000` vale também para *release*; um build de produção sem `--dart-define` aponta para HTTP sem falhar de forma explícita (o *cleartext* só está liberado no manifesto de *debug*, então a falha aparece como erro de rede genérico) | `mobile/lib/core/config/ambiente.dart:6-8` |
| N-24 | `/health` e `main.py` usam SQLAlchemy diretamente, fora dos contratos do `import-linter` (`main` não está em `root_packages`) | `main.py:16-17,69-84` |

---

## 7. Código *hardcoded* e números mágicos

| Local | Valor fixo | Problema | Destino sugerido (pelo critério do plano) |
| :--- | :--- | :--- | :--- |
| `calcular_areas_risco.py:52,85,99,107,116` | `limit=500`, `1200.0` m, `>= 2`/`>= 3`, `350.0`/`1500.0`/`150.0` m, `"CRITICA"` se `>= 3` | Heurística calibrada em conjunto, espalhada no código | `ParametrosAreasRisco` no domínio |
| `calcular_areas_risco.py:112,120,160,174` | `"Diversos"`, `"Zona Crítica {idx} — …"`, `"/painel"`, `"ALERTA_CRITICIDADE"` | Texto de UI no backend sem i18n; rota de frontend no caso de uso; tipo de evento como texto | Fábrica de notificações + `TipoEvento` |
| `buscar_conexoes.py:30-55,59-81` | 18 pesos/limiares, `METROS_POR_KM` duplicado, `NOMES_GENERICOS`, `FAMILIAS_CRIMINAIS` | Já mapeado no plano; famílias com sobreposição por substring ("DISPARO DE ARMA" em duas famílias; "HOMICIDIO CULPOSO" como crime violento) | `ParametrosMotorConexoes` + revisão das famílias |
| `emitir_alerta_vencimento.py:96,154,156,182,183,197` | `limit=500`, `"Vítima Protegida"`, `"Indivíduo Notificado"`, `papel_destinatario="DELEGADO"`, `"/medidas"`, `"MEDIDA_VENCIMENTO_ALERTA"` | Papel como texto (existe `Papel.DELEGADO`); rótulos sem i18n | `LIMITE_VARREDURA`, `Papel`, fábrica de notificações |
| `emitir_alerta_vencimento.py:255-280` | HTML do e-mail com cores e estilos inline | Apresentação dentro do caso de uso | Porta de renderização de mensagem |
| `gerir_comunicacoes.py:204,227` / `interagencias_router.py:59-60,71` | `prioridade: str = "MEDIA"`, `nivel_sigilo: str = "PADRAO"`, prefixo `"Re: "` | Enums existentes não usados na borda | `Prioridade`, `NivelSigilo` |
| `despachar_viatura.py:125` | `500` | Limite de paginação sem nome | Constante de paginação comum |
| `simulador_telemetria.py:79-88` × `settings.py:62` | `passo_destino_metros=300.0` × `35.0` | Padrão em dois lugares que divergem 8,5× | Só o `settings` |
| `settings.py:62,72` | `simulador_passo_destino_metros` **e** `simulador_velocidade_kmh` | Dois parâmetros para a mesma grandeza | Um só parâmetro |
| `settings.py:25` | `postgres:admin@localhost:5433` | Credencial de dev como padrão de código (bloqueada em produção pelo validador, mas presente) | Sem padrão, ou só no `.env.example` |
| `ocorrencias_router.py:340`, `auditoria_router.py:112` | `datetime.now(UTC)` | Relógio fora da porta `Relogio` | `get_relogio()` |
| `frontend/src/App.tsx`, `Sidebar.tsx`, `types/api.ts:4,239`, `InicioPage.tsx:19`, `ComunicacaoInteragenciasPage.tsx:36` | Listas de papéis literais | Cópias da matriz `Permissao` (ver §8.2) | Fonte única |
| `frontend/src/pages/ComunicacaoInteragenciasPage.tsx:13-30` | Nomes e cores dos departamentos | O backend já expõe os metadados dos departamentos | Consumir o endpoint |
| `frontend/src` (≈20 `placeholder`/`title`/`aria-label` e ≈25 literais) | `"Sem local"`, textos do `ThemeToggle`, placeholders de Interagências, `ariaLabel = 'Select option'` | Fora do i18n | `locales/pt` e `locales/en` |
| `docker-compose.yml:11` | `POSTGRES_PASSWORD: admin` publicado em todas as interfaces | Aceitável só em dev, sem aviso | Variável de ambiente + `127.0.0.1:` no mapeamento |

---

## 8. Inconsistências gerais

### 8.1 Código × regras do `AGENTS.md`

| Regra | Situação |
| :--- | :--- |
| "Não declare tuplas de papéis nem `if ator.papel != ...`; use `Permissao`" | **8** chamadas `ator.exigir_papel(Papel.X)` em casos de uso (`apreensoes.py:96,120`, `redefinir_prioridade.py:35`, `_decisao.py:71`, `corrigir_ocorrencia.py:31,89`, `registrar_ocorrencia_policial.py:62`, `anexar_evidencia.py:85`) e **11** `exigir_papel(Papel.X)` em rotas (`revisao_router` 8, `apreensoes_router` 2, `evidencias_router` 1, `ocorrencias_router` 1). A regra de posse ("Agente só a própria") está escrita à mão em `consultar_ocorrencias.py:59`, `_comum.py:23`, `apreensoes.py:46` e `_mapeadores.py:20` |
| "Toda mutação chama `self._tocar(instante)`" | Contornado em `medida_protetiva/entity.py:198` (N-03) e `viatura/entity.py:126` |
| Tipagem completa em código novo | Ver N-16 e N-20 |
| Métodos < 35 linhas | `CalcularAreasRisco.executar` (~85), `_processar_alerta_medida` (~80), `EnviarComunicacao.executar` e `ResponderComunicacao.executar` (~55 cada), `montar_orquestrador_despacho` (~55) |
| Sem números mágicos | §7 |
| Conventional Commits; não usar `--no-verify` | N-13 |
| Só `di.py` instancia adapters | Respeitado |

### 8.2 Frontend × backend — matriz de permissões

| Tela | Frontend libera | Backend libera | Divergência |
| :--- | :--- | :--- | :--- |
| `/inqueritos` | Delegado, Supervisor | `CONSULTAR_INQUERITOS`: + **Operador** | Operador bloqueado na UI; a Onda 0 declarou "regra única" |
| `/laudos` | Delegado, Perito, Supervisor | `CONSULTAR_LAUDOS`: + **Operador**, **Agente** | Dois papéis sem tela |
| `/medidas` | Delegado, Supervisor, Agente | `CONSULTAR_MEDIDAS`: + **Operador**, **Escrivão** | Dois papéis sem tela |
| `/interagencias` | Delegado, Supervisor, Agente, Operador, **Perito** | `ENVIAR_OFICIO`: Delegado, Supervisor, **Escrivão**, Operador | Agente e Perito veem a tela mas recebem 403 e não recebem eventos; Escrivão, que pode, não vê |
| Escrivão (todas) | Nenhuma tela | Medidas e ofícios | N-06 |

O app **mobile** não tem esse problema: espelha `Permissao` em `features/autenticacao/domain/permissao.dart` e deriva abas e rotas de uma única função (`app/guarda_rotas.dart:22-51`). É o modelo a seguir no web.

### 8.3 Documentação × código

| Documento | Afirmação | Realidade |
| :--- | :--- | :--- |
| `DOCUMENTACAO_DE_ENGENHARIA.md:921` | UC12 é "rotina de background que monitora diariamente" | Sem agendador (E-04) |
| `DOCUMENTACAO_DE_ENGENHARIA.md:939` | Alerta "exatamente uma vez" por medida | Reenvio a cada 48 h (`INTERVALO_MINIMO_ENTRE_ALERTAS`), sem guarda no modo manual, e duplicidade concorrente (N-03) |
| `DOCUMENTACAO_DE_ENGENHARIA.md:91` (RNF01) | "WebSockets e mensageria assíncrona" | Publicador em memória, sem mensageria |
| `domain/ocorrencia/status.py:78` | `EXCLUIDA` é "terminal absoluto" | Fora de `ESTADOS_TERMINAIS` (E-10) |
| `README.md:47`, `AGENTS.md:56` | `jose` | PyJWT |
| `README.md:162` | 1081 testes | 1190 + 13 E2E |
| `PLANO_REFATORACAO`, `GUIA_REFATORACAO`, `ANALISE_..._POS_MERGE` | Estados de 09/11 e 16/11 | N-14 |
| `.cursorrules`, `.github/copilot-instructions.md` | Stack sem o mobile | O `AGENTS.md` inclui Flutter/Dart |

### 8.4 Nomenclatura interna

- Tipos de evento em dois estilos: `OcorrenciaValidada`/`PosicaoAtualizada` (domínio) × `ALERTA_CRITICIDADE`/`MEDIDA_VENCIMENTO_ALERTA`/`COMUNICACAO_INTERAGENCIAS_CRIADA`/`NOTIFICACAO_EMITIDA` (casos de uso).
- `buscar_por_id` (7 portas) × `obter_por_id` (notificação e interagências).
- `atualizada_em` × `atualizado_em` (por isso existe `CAMPO_ATUALIZACAO` com `setattr` dinâmico no mixin).
- `papel_destinatario` em `dados` na notificação, mas em `dados.dados` no alerta de criticidade (`audiencia.py:44-66`).
- Paginação: `Pagina*Schema` em 5 routers e `Pagina*Output` em 2 portas, sem tipo genérico.
- Dois modelos de "lida" para notificação: global (`marcar_lida` + `salvar`, usado pela ciência de alerta) × por usuário (`registrar_leitura`).

---

## 9. Padrões de projeto: inventário, coerência e correção

**Legenda de situação:** ✅ completo e correto · 🟡 parcial ou com falha de uso · ❌ ausente onde caberia. A coluna **Δ** compara com o documento pós-merge de 16/11 (↑ melhorou, ↓ piorou, = igual, novo).

### 9.1 Visão geral

| # | Padrão | Onde | Situação | Δ | Coerência / correção | O que falta |
| :-: | :--- | :--- | :-: | :-: | :--- | :--- |
| P01 | Arquitetura Hexagonal | backend | 🟡 | = | Contratos passam; 7 imports router→router; driven adapters em `inbound/` | Contrato `independence` entre routers; schemas compartilhados; mover OSRM/resolvedor para `outbound/` |
| P02 | Composition Root / DI | `di.py` | 🟡 | = | Único ponto de instanciação, como exige o `AGENTS.md` | Parameter Object no lugar das tuplas; providers por contexto; tipar `**kw` |
| P03 | Singleton preguiçoso thread-safe | `singleton.py` | ✅ | = | *Double-checked locking* correto para o threadpool do FastAPI; ciclo de vida explícito | Corrigir o tipo de retorno (N-16) e o `ruff` (N-01) |
| P04 | Repository | `persistence/*` | ✅ | = | Contratos honrados | Unificar `obter_por_id` → `buscar_por_id` |
| P05 | Unit of Work | porta + adapter | 🟡 | ↑ | **Obrigatória** em todos os casos de uso (`6287df0`) | 37 blocos `async with self._uow` escritos à mão em 27 arquivos; notificação do alerta de vencimento fora da UoW (E-02) |
| P06 | Optimistic Offline Lock | `Versionado` + `RepositorioVersionadoSQLAlchemy` | 🟡 | ↓ | Base genérica bem desenhada | **Contornado** em `marcar_alerta_vencimento_enviado` (N-03); `FOR UPDATE` é ignorado no SQLite dos testes, então a concorrência real só é testada no PostgreSQL |
| P07 | Data Mapper (persistência) | `mappers/` | ✅ | = | Um por agregado | — |
| P08 | Query Object | `_ocorrencia_queries.py` | 🟡 | = | Só ocorrência | Estender quando os filtros dos outros crescerem |
| P09 | Template Method (gerador sequencial) | `geradores_sequenciais_sqlalchemy.py` | ✅ | = | Classe única parametrizada | — |
| P10 | Porta única de numeração | `gerador_numero_sequencial.py` | ✅ | ↑ | `TipoDocumentoSequencial` (`3f339c9`) | — |
| P11 | Template Method `ComandoAuditado` | `use_cases/_base.py` | 🟡 | ↑ | 13 comandos de **alteração** adotam; sequência correta (publica após commit) | Variante de **criação** ausente (registrar, instaurar, solicitar, conceder, despachar, enviar ofício seguem à mão); `AnexarLaudo` faz I/O externo dentro de `_aplicar` (N-04); publicador opcional com `RuntimeError` em tempo de execução |
| P12 | DTO nas portas de entrada | `ports/inbound/` | ✅ | ↑ | Sem `dict` nem entidade nas portas (`0c1b6fc`…`b481a0b`) | — |
| P13 | Mapper da aplicação (entidade → Output) | `_mapeadores.py` (7 pacotes) | ✅ | ↑ | Nenhum `MedidaProtetivaOutput(`/`InqueritoOutput(` fora dos mappers | — |
| P14 | DTO genérico de paginação | routers + `services/*.ts` | ❌ | = | — | `Pagina[T]` no backend; usar `Pagina<T>` no frontend |
| P15 | Policy / RBAC | `permissoes.py` | 🟡 | ↓ | Catálogo correto | **19 pontos** ainda usam `exigir_papel(Papel.X)` fora do catálogo (§8.1); 3 casos de uso sem `ator.exigir` (S-08) |
| P16 | Specification (posse da ocorrência) | ocorrência | ❌ | = | Regra copiada em 4 lugares do backend + frontend | Especificação nomeada no domínio |
| P17 | State Machine declarativa | 4 de 5 agregados | 🟡 | = | Ocorrência, inquérito, medida, viatura | Laudo continua com `if status` (`laudo/entity.py:110,129`); `ESTADOS_TERMINAIS` incompleto |
| P18 | Mixin `Versionado` | 5 entidades | 🟡 | ↓ | Correto quando usado | Contornado em 2 mutações (N-03) |
| P19 | Strategy | hash, roteador, resolvedor | 🟡 | = | Três aplicações corretas | Motor de conexões monolítico (7 `_pontuar_*` fixos, 417 linhas, na aplicação) |
| P20 | Parameter Object | heurísticas | ❌ | = | — | `ParametrosMotorConexoes`, `ParametrosAreasRisco`; tirar padrões do construtor do simulador |
| P21 | Registry autorregistrável (eventos de auditoria) | `domain/auditoria/evento.py` | ✅ | = | Valida formato e duplicidade no import | — |
| P22 | Factory Method | eventos, `Notificacao.criar`, `montar_*` | ✅ | = | — | Ver 7.4 (fábrica de notificações por tipo) |
| P23 | Domain Events + Observer | `PublicadorEventos` + audiência | 🟡 | = | Fan-out tolerante a falhas; audiência falha fechada | `TipoEvento` Enum; teste que exige regra para todo tipo; publicar só após commit de forma estrutural (Outbox) |
| P24 | Null Object | publicador opcional | ❌ | = | `_base.py:32`, `registrar_ocorrencia_policial.py:50`, `registrar_posicao_viatura.py:48` (auditoria opcional) | `PublicadorNulo` / auditoria obrigatória |
| P25 | Adapter (tecnologias externas) | SMTP, Argon2, JWT, HMAC, disco, OSRM | ✅ | = | — | — |
| P26 | Exception Translation | `http/erros.py` | ✅ | = | — | — |
| P27 | Middleware / Chain of Responsibility | `RequestIdMiddleware`, CORS | ✅ | = | — | — |
| P28 | Template Method para tarefas periódicas | simulador, gerador, orquestrador | ❌ | = | `SimuladorTelemetria.ligar` é síncrono e devolve `None`; os outros são `async` e devolvem `bool` | `TarefaPeriodica` |
| P29 | Context Provider (React) | `useAuth`, `useTheme`, `useToast` | ✅ | = | — | — |
| P30 | Observer de tempo real (frontend) | `tempoRealService.ts` | 🟡 | = | Conexão única compartilhada; reenvio de estado a assinantes tardios (`4d7d0ba`) | Trocar *polling* do sino (15 s) e do contador (30 s) por eventos |
| P31 | Service Layer + Interceptor | `services/*.ts` | ✅ | = | — | — |
| P32 | RBAC no frontend | `App.tsx`, `Sidebar.tsx` | 🟡 | ↓ | Divergência com o backend persiste e agora afeta 5 papéis (§8.2) | Fonte única (idealmente vinda do backend) |
| P33 | Container/Presentational + Hooks | páginas | 🟡 | = | Hooks extraídos para notificações e fila | Páginas de 740–1362 linhas |
| P34 | Componente composto (`Modal`, `Select`) | `components/common` | 🟡 | = | 9 *backdrops*, 5 com `role="dialog"`; `SelectField` ainda coexiste com `GlideSelect` | `<Modal>` acessível único |
| P35 | Test Double + Contract Test | `tests/fakes/`, `contratos/` | 🟡 | ↑ | Contrato estendido a inquérito, laudo e medida | 24 fakes locais; sem contrato para notificação, interagências, usuário, ordem (N-15) |
| M1 | Ports & Adapters no mobile | `features/*/{domain,application,data,presentation}` | ✅ | novo | Validado por `test/arquitetura_test.dart` | Executar a suíte (não verificada aqui) |
| M2 | Composition Root no mobile | `lib/app/di.dart` | ✅ | novo | Providers que falham até serem configurados | — |
| M3 | Policy no cliente (mobile) | `permissao.dart` + `guarda_rotas.dart` | ✅ | novo | Fonte única de abas e rotas por papel | Replicar no web |
| M4 | Repository + Mapper (mobile) | `data/*_mapper.dart` | ✅ | novo | — | — |
| M5 | Design tokens (mobile) | `core/apresentacao/design/` | ✅ | novo | Sem `Color(0x…)` fora da paleta | — |

**Totais:** 19 ✅, 16 🟡, 5 ❌. (Três padrões caíram de ✅ para 🟡 — P06, P15 e P18 — não porque o código piorou, mas porque esta revisão encontrou pontos que os contornam.)

### 9.2 Padrões com falha de implementação (não só incompletos)

1. **Optimistic Offline Lock contornado (P06/P18).** A infraestrutura está correta, mas uma mutação de domínio que não chama `_tocar` torna a checagem inócua para aquele fluxo (N-03). Um padrão de concorrência só protege se **toda** mutação passar por ele; hoje nada impede uma entidade de alterar campos diretamente. Recomendação: teste de domínio que, para cada método público mutador das 5 entidades versionadas, verifique o incremento de `versao` (ou documentação explícita das exceções, como a posição GPS).
2. **Template Method usado com efeito externo no gancho (P11).** O contrato do `ComandoAuditado` é transacional; colocar gravação em disco em `_aplicar` (N-04) rompe a garantia "falha desfaz o conjunto". Ou o template ganha um gancho pós-validação para efeitos externos com compensação, ou a docstring precisa proibir efeitos externos nos ganchos internos.
3. **Policy contornada (P15).** O catálogo `Permissao` é a fonte declarada, mas `exigir_papel(Papel.X)` continua disponível em `Ator` e em `deps.py`, e é usado em 19 pontos. Enquanto a porta lateral existir, o catálogo não é fonte única. Faltam permissões para as ações do Agente (registrar, corrigir, anexar evidência, apreender) e do Delegado (validar, devolver, rejeitar, redefinir prioridade, arquivar, excluir).
4. **Observer com ordem de publicação manual (P23).** Só os casos de uso do `ComandoAuditado` têm a ordem "commit → publicar" garantida pela estrutura; os demais dependem de disciplina, e o alerta de vencimento já a viola (E-02).

### 9.3 Coerência entre padrões

- **Bons encaixes:** eventos de auditoria tipados (conteúdo) + `ComandoAuditado` (sequência) + UoW obrigatória (atomicidade) formam um conjunto coerente que fecha o RNF03 para os comandos de alteração. Repository + Data Mapper + base versionada deixaram a persistência uniforme.
- **Desencaixes:** a camada de aplicação tem três estilos convivendo — comando sobre template (13), comando à mão com UoW (~22) e consulta pura; e dois mecanismos de autorização (`exigir` e `exigir_papel`). O frontend web não acompanhou o padrão de Policy que o backend e o mobile adotaram.

---

## 10. Pontos de melhoria

Recomendações sem código, agrupadas por tema. Entre parênteses, os achados que cada uma resolve.

### 10.1 Corretude e transação
1. Filtrar por estados visíveis e por janela **no SQL** antes de qualquer `LIMIT`, e ordenar por recência sempre que houver corte: áreas de risco, motor de conexões e varredura de medidas (E-01, N-02, T-07).
2. Toda mutação de entidade versionada passa por `_tocar`, com teste de domínio que garanta isso (N-03).
3. Efeitos externos (disco, e-mail) só depois da validação de domínio, com compensação em caso de falha do commit (E-05, E-06, N-04).
4. Isolar falhas por item na varredura de medidas e devolver o resultado parcial (N-07, N-08).
5. Variante de criação do `ComandoAuditado` para os ~6 comandos de criação ainda escritos à mão (P11).

### 10.2 Segurança
6. Ciência de alerta: conferir tipo e destinatário e registrar leitura por usuário (S-01, E-07).
7. `X-Forwarded-For` da direita para a esquerda (S-02, N-05).
8. `ator.exigir` em todos os casos de uso de inteligência e alerta; permissão própria para áreas de risco (S-06, S-08).
9. Revalidar usuário ativo/papel no *keep-alive* do WebSocket e filtrar eventos operacionais pela permissão de acompanhamento (S-05, N-10).
10. Departamento de origem derivado do cadastro ou, no mínimo, validado pelo enum existente (S-07, N-09).
11. Expurgo periódico no limitador e limite por conta; tempo de resposta constante no login (S-03, S-04).
12. `SecretStr` nos segredos; CSP restrita à origem da API (Q-14, S-09).

### 10.3 Arquitetura
13. Contratos novos no `import-linter`: routers independentes, `http` ↛ `simulador`, use case ↛ outro pacote de use case (A-07, P01).
14. Manchas criminais como serviço de domínio consumido pelos dois casos de uso, em vez de porta de entrada injetada (N-11, P19, P20).
15. `di.py` dividido por contexto, com objetos de dependências nomeados (A-01, P02).
16. Remover `exigir_papel` de `Ator` e de `deps.py` depois de criar as permissões que faltam (P15).

### 10.4 Frontend
17. Matriz de telas derivada de uma fonte única, idealmente das permissões devolvidas pelo backend, como já faz o mobile (F-01, N-06, P32).
18. ESLint com regras de hooks no CI e no pre-commit (F-02, H-08).
19. Sino e contador por evento, sem *polling* (F-05, P30).
20. Quebra das páginas grandes e `<Modal>` acessível único (F-04, P33, P34).
21. Cypress para inquéritos, laudos, medidas e interagências, e execução no CI (F-07, N-12).

### 10.5 Processo, CI e documentação
22. Instalar o pre-commit em cada clone e alinhar o texto do hook ao `AGENTS.md` (N-01, N-13).
23. `npm ci` sem *fallback*, `uv sync --locked`, auditoria de dependências Python, `.python-version` (N-12, H-04).
24. Atualizar `PLANO_REFATORACAO` (cabeçalho e métricas), marcar `GUIA_REFATORACAO` e a análise pós-merge como históricos e apontar para este documento; corrigir `README` e `AGENTS.md` (N-14).
25. Decidir sobre o UC12: implementar o agendamento ou ajustar a documentação de engenharia (E-04) — decisão da equipe, pois o `AGENTS.md` veda ampliar escopo sem aprovação.

---

## 11. O que falta fazer — backlog priorizado

Ordem que combina severidade, esforço e dependência. Cada correção de bug deve entrar com teste de regressão que falhe no código atual (regra do plano).

| Prioridade | Itens | Por quê | Esforço |
| :-: | :--- | :--- | :-: |
| **P0 — imediato** | N-01 (ruff), N-13 (instalar hook) | O CI está reprovando a branch | Mínimo |
| **P1 — segurança e dados errados** | S-01/E-07, N-05/S-02, E-01 + N-02, S-06, S-08 | IDOR, IP forjável na auditoria, dados incorretos exibidos e usados no RF06 | Baixo, localizado |
| **P2 — integridade (RNF03)** | N-03, E-02, N-07, N-08, E-05 + N-04, E-06, E-11 | Alertas duplicados, eventos antes do commit, arquivos órfãos | Baixo a médio |
| **P3 — acesso no frontend** | F-01, N-06, 7.7/P32 | Usuários com permissão real sem tela; Escrivão sem uso do sistema web | Médio |
| **P4 — disponibilidade e requisito** | E-03, E-04 (decisão), S-03, S-04, S-05, N-10 | SMTP na requisição; UC12; memória do limitador; sessão WS | Médio |
| **P5 — prevenir reincidência** | P23 (`TipoEvento`), P15 (fim do `exigir_papel`), P11 (variante de criação), A-07 (contratos), N-15 (contratos de repositório), T-01 | Transformam classes de bug em erro de build/teste | Médio |
| **P6 — dívida estrutural** | Onda 2 restante (motor de conexões com Strategy, `Parametros*`, `METROS_POR_KM`, funções longas), Onda 3 restante (schemas HTTP, `di.py` em providers, `SecretStr`, simulador sem padrões duplicados, enums de departamento/papel, nome do campo de atualização), Onda 4 (páginas, modais, `SeletorOcorrencia`, i18n, estilos), P14, P16, P17, P24, P28, P34 | Manutenibilidade | Alto, incremental |
| **P7 — higiene e documentação** | H-01 a H-08, N-12, N-14, N-16 a N-24, Q-05 a Q-14, 7.10, Wiki e diagramas (Onda 5) | Baixo risco, bom como aquecimento | Baixo |

### 11.1 Pendências do plano de refatoração ainda abertas

Para não depender de outro arquivo, estas são as caixas ainda não marcadas no `PLANO_REFATORACAO_2026-11.md`:

- **Onda 1:** enums em `departamento_origem` e `papel_destinatario`.
- **Onda 2:** motor de conexões no domínio com Strategy, `ParametrosMotorConexoes`, revisão de `FAMILIAS_CRIMINAIS`, motivos estruturados, reuso de `normalizar_cpf`/`para_utc`; `ParametrosAreasRisco` e serviço de manchas; `METROS_POR_KM`, `TAMANHO_HASH_SHA256` e `LIMITE_VARREDURA` únicos; decomposição das funções longas; limpeza das portas (métodos sem uso, paginação, `UsuarioOutput` duplicado).
- **Onda 3:** schemas e conversores HTTP sem import entre routers; `di.py` em providers; contratos novos do `import-linter`; projeção na exportação; `SecretStr`; simulador sem padrões duplicados; nome único do campo de atualização (com migração).
- **Onda 4:** `<TempoRealProvider>` com notificações por *push*; componentes comuns (`<Modal>`, `<SeletorOcorrencia>`, `usePaginacao`, formulários); quebra das páginas; badges por tipo de conexão; tipos centralizados; i18n e estilos; Cypress das telas que faltam.
- **Onda 5:** testes unitários de inquérito (`consultar`/`instaurar`), laudo, medida, `linha_do_tempo`, `emitir_credencial_telemetria`; higiene da suíte; Wiki; diagramas; UC12–UC14 na documentação; marcar documentos históricos; reduzir regras de agentes a ponteiros.

---

## 12. Limitações desta revisão

1. **Nenhuma alteração** de código, teste, configuração ou lógica; nenhum *patch* ou trecho de implementação foi produzido. Os comandos de verificação geraram apenas artefatos ignorados pelo Git (cache, `.coverage`).
2. **Mobile não executado:** o SDK do Flutter não está instalado nesta máquina; `dart format`, `flutter analyze` e `flutter test` não rodaram. A análise do app foi por leitura de estrutura, configuração e pontos de risco, não linha a linha.
3. **Sem E2E, Cypress nem PostgreSQL real:** os 13 testes E2E foram pulados, os specs Cypress não foram executados e as migrações não foram aplicadas contra o PostgreSQL 16. Achados de concorrência (N-03) são inferidos do código; o `FOR UPDATE` não tem efeito no SQLite dos testes.
4. **Sem exploração ativa:** os achados de segurança vêm de leitura de código, sem teste de intrusão.
5. **Sem auditoria de dependências com ferramenta** (`npm audit`, `pip-audit`) nesta rodada.
6. **Cobertura por amostragem** nas páginas grandes do frontend, nos componentes visuais, nas 19 migrações, nos *locales* e nos diagramas UML; o restante foi lido nos pontos de risco e varrido por padrões.
7. **Sem decisões de escopo:** itens como o agendamento do UC12 são apontados como divergência entre documentação e código; implementar ou ajustar o documento é decisão da equipe (`AGENTS.md` §1).
8. Contagens por `grep` podem variar em ±1 conforme o critério de busca.
