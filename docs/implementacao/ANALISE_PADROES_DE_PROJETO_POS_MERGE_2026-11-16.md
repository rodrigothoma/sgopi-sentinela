# Análise de Padrões de Projeto pós-merge — SGOPI Sentinela (16/11/2026)

**Escopo:** `backend/src/` (285 arquivos Python, ~21 mil linhas com migrações), `backend/tests/` e `frontend/src/` (102 arquivos, ~16,5 mil linhas TS/TSX), no estado da branch `matheus-Fastapi` **depois da reconciliação do merge `1eb1aab` com a `dev`**, que deixou o backend subindo de novo e o `scripts/verificar.sh` verde.

**Por que refazer.** A análise anterior ([`ANALISE_PADROES_DE_PROJETO_2026-11-16.md`](ANALISE_PADROES_DE_PROJETO_2026-11-16.md)) mediu o código da Onda 2 (`c9ed4b7`). Na reconciliação, a camada de aplicação voltou ao desenho da `dev`, então vários blocos que aquele documento dava como aplicados deixaram de existir. São eles: `ComandoAuditado`, a porta única `GeradorNumeroSequencial`, o motor de conexões com Strategy, `ParametrosAreasRisco` e os `_mapeadores` por pacote. Em sentido contrário, a `dev` trouxe padrões que lá apareciam como pendentes: mappers de persistência para todos os agregados, mixin de controle de versão nos repositórios e eventos de auditoria tipados. Este documento substitui o anterior como retrato do código atual. O anterior fica como registro histórico da Onda 2.

---

## Sumário

1. [Método e escalas](#1-método-e-escalas)
2. [Visão geral](#2-visão-geral)
3. [O que mudou desde a análise anterior](#3-o-que-mudou-desde-a-análise-anterior)
4. [Padrões arquiteturais](#4-padrões-arquiteturais)
5. [Padrões de persistência](#5-padrões-de-persistência)
6. [Padrões da camada de aplicação](#6-padrões-da-camada-de-aplicação)
7. [Padrões de domínio](#7-padrões-de-domínio)
8. [Eventos e tempo real](#8-eventos-e-tempo-real)
9. [Adapters e infraestrutura](#9-adapters-e-infraestrutura)
10. [Frontend](#10-frontend)
11. [Testes](#11-testes)
12. [Padrões sugeridos e justificativas](#12-padrões-sugeridos-e-justificativas)
13. [Priorização](#13-priorização)
14. [Correções aplicadas](#14-correções-aplicadas)

---

## 1. Método e escalas

### 1.1 Como a varredura foi feita

A varredura combinou leitura dos blocos centrais com contagens por `grep` e por AST (tamanho de funções). Os blocos lidos foram `domain/shared/*`, `domain/auditoria/*`, `application/use_cases/**`, `infrastructure/di.py`, `adapters/outbound/persistence/*`, `websocket/audiencia.py`, `services/tempoRealService.ts`, `hooks/useTempoReal.ts`, `App.tsx` e `Sidebar.tsx`. As contagens medem quantos módulos usam o bloco reutilizável e quantos ainda repetem o código à mão. Os números podem variar em ±1 conforme o critério de busca.

### 1.2 Situação do padrão

| Símbolo | Situação | Critério |
| :---: | :--- | :--- |
| ✅ | **Totalmente implementado** | O padrão existe e é usado em todos (ou quase todos) os pontos onde cabe |
| 🟡 | **Parcialmente implementado** | O padrão existe, mas parte dos pontos onde caberia repete o código à mão, ou a implementação tem falha estrutural |
| ❌ | **Não implementado** | O código mostra o problema que o padrão resolve, mas o padrão não foi aplicado |

### 1.3 Criticidade (risco de deixar como está)

| Nível | Critério (basta um) |
| :---: | :--- |
| 🔴 **Alta** | Pode causar defeito de correção ou segurança (concorrência, transação, permissão, evento perdido) ou trava a evolução de muitos módulos |
| 🟠 **Média** | Divergência provável entre cópias, dificuldade de teste ou regra de negócio fora do lugar, sem defeito imediato |
| 🟢 **Baixa** | Custo de manutenção ou legibilidade, sem risco funcional |
| ⚪ **Informativa** | Padrão bem aplicado, registrado como referência |

### 1.4 Redundância

| Nível | Critério |
| :---: | :--- |
| **R3** | 5 ou mais cópias, ou a mesma regra em camadas diferentes (backend × frontend) |
| **R2** | 3 ou 4 cópias |
| **R1** | 2 cópias |
| **R0** | Fonte única |

---

## 2. Visão geral

| # | Padrão | Onde | Situação | Criticidade | Redundância |
| :-: | :--- | :--- | :-: | :-: | :-: |
| P01 | Arquitetura Hexagonal (Ports & Adapters) | backend inteiro | 🟡 | 🟠 | R2 |
| P02 | Composition Root / Injeção de Dependência | `infrastructure/di.py` | 🟡 | 🔴 | R3 |
| P03 | Singleton (preguiçoso, thread-safe) | `infrastructure/singleton.py` + `di.py` | ✅ | ⚪ | R0 |
| P04 | Repository | `persistence/*_repositorio_sqlalchemy.py` | ✅ | ⚪ | R0 |
| P05 | Unit of Work | porta + adapter SQLAlchemy | 🟡 | 🔴 | R3 (uso) |
| P06 | Optimistic Offline Lock (`Versionado` + `ControleVersaoMixin`) | domínio + persistência | ✅ | ⚪ | R0 |
| P07 | Data Mapper (persistência) | `persistence/mappers/` | ✅ | ⚪ | R0 |
| P08 | Query Object / Builder | `_ocorrencia_queries.py` | 🟡 | 🟢 | R1 |
| P09 | Template Method (gerador sequencial) | `geradores_sequenciais_sqlalchemy.py` | ✅ | ⚪ | R0 |
| P10 | Portas de numeração por tipo | `ports/outbound/gerador_*` | 🟡 | 🟢 | R3 |
| P11 | Template Method de comando auditado | casos de uso | ❌ | 🟠 | R3 |
| P12 | DTO nas portas de entrada | `ports/inbound/` | 🟡 | 🟠 | R2 |
| P13 | Data Mapper da aplicação (entidade → Output) | `use_cases/*/` | 🟡 | 🟠 | R2 |
| P14 | DTO genérico de paginação | routers + `services/*.ts` | ❌ | 🟢 | R3 |
| P15 | Policy / RBAC (`Permissao`) | backend | ✅ | ⚪ | R1 |
| P16 | Specification (posse da ocorrência) | casos de uso de ocorrência | ❌ | 🟠 | R2 |
| P17 | State Machine declarativa | 4 de 5 agregados | 🟡 | 🟢 | R0 |
| P18 | Mixin `Versionado` (domínio) | 5 entidades | ✅ | 🟢 | R0 |
| P19 | Strategy | hash, roteador, resolvedor | 🟡 | 🟠 | R1 |
| P20 | Parameter Object (`Parametros*`) | heurísticas do domínio | ❌ | 🟠 | R2 |
| P21 | Registry autorregistrável (eventos de auditoria) | `domain/auditoria/evento.py` | ✅ | ⚪ | R0 |
| P22 | Factory Method | eventos, `Notificacao.criar`, `montar_*` | ✅ | ⚪ | R0 |
| P23 | Domain Events + Observer (Pub/Sub) | `PublicadorEventos` | 🟡 | 🔴 | R2 |
| P24 | Null Object | publicador opcional | ❌ | 🟢 | R0 |
| P25 | Adapter (tecnologias externas) | SMTP, Argon2, JWT, HMAC, disco, OSRM | ✅ | ⚪ | R0 |
| P26 | Exception Translation | `adapters/inbound/http/erros.py` | ✅ | ⚪ | R0 |
| P27 | Middleware / Chain of Responsibility | `RequestIdMiddleware`, CORS | ✅ | ⚪ | R0 |
| P28 | Template Method para tarefas periódicas | simulador, gerador, orquestrador | ❌ | 🟢 | R2 |
| P29 | Context Provider (React) | `useAuth`, `useTheme`, `useToast` | ✅ | ⚪ | R0 |
| P30 | Observer de tempo real no frontend | `assinarTempoReal` + *polling* | 🟡 | 🟠 | R2 |
| P31 | Service Layer + Interceptor (HTTP) | `services/*.ts`, `api.ts` | ✅ | ⚪ | R0 |
| P32 | RBAC no frontend | `App.tsx`, `Sidebar.tsx` | 🟡 | 🟠 | R3 |
| P33 | Container/Presentational + Custom Hooks | páginas | 🟡 | 🟠 | R2 |
| P34 | Componente composto (`Modal`, `Select`) | `components/common` | 🟡 | 🟢 | R3 |
| P35 | Test Double compartilhado + testes de contrato | `tests/fakes/`, `tests/integration/contratos/` | 🟡 | 🟢 | R2 |

**Totais (35 padrões):** 15 totalmente implementados (✅), 13 parciais (🟡) e 7 ausentes onde caberiam (❌). Por criticidade: 3 🔴, 11 🟠, 8 🟢 e 13 ⚪. Os totais já incluem a correção do P03 (ver [§14](#14-correções-aplicadas)); antes dela eram 14 ✅ e 14 🟡.

---

## 3. O que mudou desde a análise anterior

| Padrão | Antes (Onda 2) | Agora | Motivo |
| :--- | :-: | :-: | :--- |
| Optimistic Offline Lock na persistência | 🟡 (5 cópias de `_verificar_versao`) | ✅ | A `dev` extraiu `ControleVersaoMixin` (`persistence/_concorrencia.py`), usado pelos 5 repositórios versionados |
| Data Mapper na persistência | 🟡 (2 de 9) | ✅ | A `dev` criou mappers para os 9 agregados em `persistence/mappers/` |
| Catálogo de auditoria | 🟡 (Enum mantido à mão) | ✅ | Eventos tipados com registro automático (`EventoAuditoria.__init_subclass__`) e `GET /v1/auditoria/catalogo` |
| Template Method `ComandoAuditado` | 🟡 (5 adotantes) | ❌ | Removido na reconciliação; os 28 casos de uso que gravam repetem o bloco UoW → auditoria → commit → publicar |
| Numeração por `TipoNumeracao` | ✅ (porta única) | 🟡 | Voltaram as 5 portas por tipo da `dev`, mais `GeradorNumeroOficio`; o adapter já está unificado |
| Strategy no motor de conexões | ✅ | ❌ (no motor) | `buscar_conexoes.py` voltou a ter 7 funções `_pontuar_*` fixas em 421 linhas |
| Parameter Object (`ParametrosMotorConexoes`, `ParametrosAreasRisco`) | 🟡 | ❌ | Pesos e raios voltaram a ser constantes soltas ou literais |
| Mapeadores da aplicação (`_mapeadores.py`) | ✅ | 🟡 | Sobraram 2 pacotes (`ocorrencia`, `laudo`); `MedidaProtetivaOutput` é montado em 4 arquivos |
| DTO nas portas de entrada | ✅ | 🟡 | Voltaram portas que devolvem entidade ou `dict` (notificações, interagências, inteligência, alertas) |
| UoW obrigatória | ✅ | 🟡 | 4 casos de uso aceitam `uow=None` via `executar_em_transacao` |
| Tempo real no frontend | 🟡 🔴 (uma conexão por tela) | 🟡 🟠 | Um único `ClienteTempoReal` compartilhado (`assinarTempoReal`); restam os *pollings* |

**Leitura geral.** A persistência evoluiu: os três padrões dela que estavam parciais agora estão completos. A camada de aplicação regrediu: ela concentra os achados 🟠 e 🔴 deste documento, e a maioria tem solução já desenhada no histórico (`de18f02`), que precisa ser reescrita sobre os eventos de auditoria tipados.

---

## 4. Padrões arquiteturais

### P01 · Arquitetura Hexagonal — 🟡 · 🟠 · R2

**Implementado.** As cinco camadas existem, e os quatro contratos do `import-linter` passam com 0 violações. Há 31 portas de entrada e 27 de saída, todas `abc.ABC`.

**Falta.**

| Desvio | Evidência | Efeito |
| :--- | :--- | :--- |
| Routers importam outros routers | 7 imports em `http/v1/`: `despacho_router` usa os privados `_detalhe` e `_schema` de `ocorrencias_router` e `viaturas_router`; `ocorrencias_router` importa de `apreensoes_router`; `evidencias_router`, `revisao_router` e `ocorrencias_publico_router` importam de `ocorrencias_router` | Acoplamento lateral, risco de import circular, funções `_` usadas como API pública |
| Portas de entrada que expõem entidades de domínio | `interface_notificacoes.py` devolve `Notificacao`; `interface_comunicacoes_interagencias.py` devolve `ComunicacaoInteragencias` | O router passa a depender da forma da entidade; mudar o domínio quebra a borda HTTP |
| Contratos ausentes no `import-linter` | routers ↛ routers; `http` ↛ `simulador` | Os desvios acima não quebram o build |

**Padrão sugerido:** um pacote `adapters/inbound/http/schemas/` com os *Response Models* compartilhados (Pydantic) e um contrato `independence` do `import-linter` entre os módulos de `v1/`. **Justificativa:** schema compartilhado é dado, não comportamento. Num módulo neutro, os routers deixam de depender uns dos outros, e o contrato impede a volta do problema sem depender de revisão manual.

### P02 · Composition Root / Injeção de Dependência — 🟡 · 🔴 · R3

**Implementado.** `infrastructure/di.py` é o único lugar que instancia adapters, como exige o `AGENTS.md`.

**Falta.**

| Problema | Evidência |
| :--- | :--- |
| Arquivo único com 1234 linhas e 99 fábricas `get_*` | `di.py` |
| Dependências agrupadas em tuplas posicionais sem tipo | `_deps_revisao` (`di.py:508`), `_deps_acesso_evidencia` (`:462`), `_deps_gestao_usuarios` (`:1210`); 13 fábricas fazem `*deps` |
| `**kw` sem tipo nas fábricas de longa duração | 17 `kw.get("x", settings.x)` em `montar_simulador`, `montar_gerador` e `montar_orquestrador_despacho` (esta com 51 linhas) |

**Por que 🔴.** Todo caso de uso novo passa por este arquivo. Uma troca de ordem dentro de `*deps` (relógio no lugar de auditoria, por exemplo) não é detectada pelo `mypy` e chega à produção.

**Padrão sugerido:** *Parameter Object* tipado (`@dataclass(frozen=True) ContextoRevisao`) no lugar das tuplas, e *Provider Modules* (um módulo por contexto em `infrastructure/providers/`) reexportados por `di.py`. **Justificativa:** o Parameter Object troca posição por nome, e o erro vira falha de tipo. Os providers mantêm um único *composition root* lógico (a regra do `AGENTS.md` continua valendo: só `infrastructure/` instancia adapters) e cortam o arquivo em partes revisáveis. Um framework de DI (`dependency-injector`, `punq`) foi descartado de propósito: o `Depends` do FastAPI já resolve o grafo, e uma biblioteca nova fere a stack oficial.

### P03 · Singleton — ✅ · ⚪ · R0 (corrigido; antes 🟡 · 🟠)

**Achado original.** O `di.py` criava no **import** o publicador, o relógio, o gerenciador de conexões, o JWT, o armazenamento, os limitadores e o SMTP (antigas linhas 252-269), e montava o simulador, o gerador e o orquestrador com `AsyncSessionLocal` (antigas linhas 655, 706 e 775). A instância era única, mas o import era efeito colateral: qualquer teste ou script que só quisesse uma fábrica criava adapters e as três tarefas de longa duração. Além disso, não havia como saber o que tinha sido criado nem como descartar.

**Situação atual.** Os 14 objetos de estado compartilhado são singletons preguiçosos e thread-safe (`infrastructure/singleton.py`), registrados em `di.SINGLETONS` e encerrados pelo `lifespan` (`di.encerrar_singletons`). O detalhamento está em [§14.1](#141-p03--singleton-preguiçoso-thread-safe-e-com-ciclo-de-vida).

**Resíduo fora do escopo do P03.** `infrastructure/database/connection.py` ainda cria `engine` e `AsyncSessionLocal` no import. O efeito é menor, porque `create_async_engine` não abre conexão até o primeiro uso, e mexer nisso afeta a fixture de banco dos testes de integração. Fica registrado para quando P02 for tratado.

---

## 5. Padrões de persistência

### P04 · Repository — ✅ · ⚪

Nove repositórios SQLAlchemy implementam portas `Repositorio*`. As fakes de `tests/fakes/` honram os mesmos contratos.

**Ressalva de nomenclatura (🟢):** 7 portas usam `buscar_por_id` e 2 usam `obter_por_id` (`repositorio_notificacao.py` e `repositorio_comunicacao_interagencias.py`). Foi essa divergência que gerou erros de tempo de execução no merge. Vale padronizar num único nome.

### P05 · Unit of Work — 🟡 · 🔴 · R3 (uso)

A porta `UnidadeDeTrabalho` é um gerenciador de contexto assíncrono com `commit`/`rollback`. Há dois problemas:

1. **UoW opcional em 4 casos de uso.** São `calcular_areas_risco.py`, `emitir_alerta_vencimento.py`, `gerir_comunicacoes.py` e `gerir_notificacoes.py`, que aceitam `UnidadeDeTrabalho | None` e usam `executar_em_transacao` (`use_cases/transacao.py`). Sem UoW, a gravação fica a cargo de quem chamou, e o ofício, as notificações e a auditoria podem ser confirmados separadamente. O próprio helper diz que deveria sair "quando a UoW passar a ser obrigatória".
2. **Bloco repetido.** Há 38 blocos `async with self._uow:` com `commit()` manual, espalhados por 28 arquivos (ver P11).

**Padrão sugerido:** tornar a UoW obrigatória (remover `| None` e `executar_em_transacao`) e centralizar o bloco no template de P11. **Justificativa:** a atomicidade entre o dado de negócio e a auditoria é exigência do RNF03, e só fica garantida se nenhum caminho puder gravar fora de uma transação.

### P06 · Optimistic Offline Lock — ✅ · ⚪

O domínio usa `Versionado._tocar()` em 5 entidades, e a persistência usa `ControleVersaoMixin._verificar_versao()` (`persistence/_concorrencia.py`) nos 5 repositórios versionados. Não há mais `with_for_update` fora do mixin. **Pendência de teste:** a bateria de contrato `tests/integration/contratos/test_contrato_repositorios_versionados.py` cobre só ocorrência e viatura. Inquérito, laudo e medida usam o mixin sem esse teste.

### P07 · Data Mapper (persistência) — ✅ · ⚪

Há um mapper por agregado em `persistence/mappers/` (9 arquivos), reexportados no `__init__`. Helpers comuns de data ficam em `_datas.py` (`aware_opcional`).

### P08 · Query Object / Builder — 🟡 · 🟢 · R1

`_ocorrencia_queries.py` (`OcorrenciaQueryBuilder`) monta filtros e contagem da listagem de ocorrências. Os repositórios de inquérito, laudo e medida montam filtros e paginação no próprio método `listar`. Hoje isso não pesa. Só vale estender o padrão quando esses filtros crescerem (busca textual, período).

### P09 · Template Method no gerador sequencial — ✅ · ⚪

`GeradorSequencialSQLAlchemy` concentra o *upsert* atômico (`INSERT … ON CONFLICT … RETURNING`), e 6 subclasses só informam tabela e formatador.

### P10 · Portas de numeração por tipo — 🟡 · 🟢 · R3

Existem 6 portas com a mesma assinatura `proximo(ano) -> str`: `GeradorProtocolo`, `GeradorNumeroInquerito`, `GeradorNumeroLaudo`, `GeradorNumeroMedida`, `GeradorNumeroOrdem` e `GeradorNumeroOficio`, esta última dentro de `repositorio_comunicacao_interagencias.py` e com o nome `proximo_numero`. Cada uma tem uma função `formatar_*` que só muda o prefixo.

**Padrão sugerido:** uma porta `GeradorNumeroSequencial.proximo(tipo, ano)` com `TipoNumeracao(str, Enum)` no domínio, como desenhado em `991fab2`. **Justificativa:** o formato `PREFIXO-AAAA-NNNNNN` é regra única do negócio e deve ter uma fonte só, e um documento numerado novo passa a custar um membro de enum, não uma porta, um adapter e uma fábrica no `di.py`. Criticidade 🟢 porque as cópias são triviais e o adapter já está unificado.

---

## 6. Padrões da camada de aplicação

### P11 · Template Method de comando auditado — ❌ · 🟠 · R3

**Situação.** Não existe classe base de comando. O mesmo esqueleto está escrito à mão em **28 arquivos** (38 blocos UoW e 37 chamadas `auditoria.registrar`): autorizar → carregar → aplicar → salvar → auditar → commit → publicar. Os eventos de auditoria tipados (`Evento.de(...)` + `ator.contexto_auditoria(agora)`) já padronizam o **conteúdo** do registro. Falta padronizar a **sequência**.

| Grupo | Exemplos | Variante necessária |
| :--- | :--- | :--- |
| Alteram agregado existente | `revisar_ocorrencia`, `redefinir_prioridade`, `corrigir_ocorrencia`, `renovar_medida`, `revogar_medida`, `vincular_ocorrencias`, `encerrar_ocorrencia`, `gerir_viaturas` | `ComandoAuditado` (carregar + aplicar) |
| Criam agregado | `registrar_ocorrencia_policial`, `instaurar_inquerito`, `solicitar_laudo`, `conceder_medida`, `despachar_viatura`, `gerir_comunicacoes` | `ComandoCriacaoAuditado` (criar) |
| Auditam leitura ou acesso | `acessar_evidencia`, `baixar_laudo`, `autenticar_documento`, `registrar_exportacao` | Função `auditar_acesso(...)`; não precisa de template |

O risco é a ordem: em `corrigir_ocorrencia.py` o commit está na linha 78 e a publicação na 98; em `gerir_viaturas.py`, nas linhas 67 e 92. Hoje está correto, mas cada caso de uso novo pode publicar antes do commit. Esse foi o defeito E-02 da análise crítica.

**Padrão sugerido:** *Template Method* (`ComandoAuditado[E, I, S]`, como em `de18f02:application/use_cases/_base.py`), reescrito para receber o **evento tipado** em vez de `OperacaoAuditada`/`EntidadeAuditada`. Por exemplo, um gancho `_evento(entidade, antes) -> EventoAuditoria`. **Justificativa:** a sequência é invariante e cada caso de uso só varia nos passos, que é exatamente o problema que o Template Method resolve. Juntar os dois padrões (Template Method para a sequência e eventos tipados para o conteúdo) aproveita o que cada branch fez de melhor. Strategy ou decorators foram descartados como alternativa: a sequência tem estado compartilhado entre os passos (agregado carregado, estado antes, instante), o que favorece herança com ganchos.

### P12 · DTO nas portas de entrada — 🟡 · 🟠 · R2

As portas de ocorrência, viatura, despacho, inquérito, laudo, medida, usuário e auditoria usam dataclasses `*Input`/`*Output`. As exceções são:

| Porta | Retorno ou entrada |
| :--- | :--- |
| `interface_inteligencia_areas_risco.py` | `executar(...) -> list[dict]` e `executar(ator, dados_alerta: dict) -> dict` |
| `interface_alertas_vencimento_medida.py` | `-> dict` |
| `interface_notificacoes.py` | devolve `Notificacao` e `tuple[list[Notificacao], int]` |
| `interface_comunicacoes_interagencias.py` | devolve `ComunicacaoInteragencias` |

**Padrão sugerido:** *Data Transfer Object* (`AreaRiscoOutput`, `AlertaCriticidadeInput`, `NotificacaoOutput`, `ComunicacaoOutput`). **Justificativa:** com `dict`, o contrato entre caso de uso e router fica implícito, e uma chave errada (`"total_24h"`) só falha em tempo de execução. Com entidade na borda, o router depende do domínio. O DTO resolve as duas coisas e deixa o `mypy` verificar o contrato.

### P13 · Data Mapper da aplicação (entidade → Output) — 🟡 · 🟠 · R2

Só `ocorrencia/_mapeadores.py` e `laudo/_mapeadores.py` existem. `MedidaProtetivaOutput(` é montado em 4 arquivos (`conceder`, `renovar`, `revogar`, `consultar_medidas`) e `InqueritoOutput(` em 3 (`instaurar`, `vincular`, `consultar`). Um campo novo na medida precisa ser lembrado em quatro lugares.

**Padrão sugerido:** um mapper por pacote (`medida_protetiva/_mapeadores.py`, `inquerito/_mapeadores.py`), seguindo os dois que já existem. **Justificativa:** é a mesma razão do Data Mapper da persistência (P07): uma única tradução por agregado.

### P14 · DTO genérico de paginação — ❌ · 🟢 · R3

No frontend, `types/api.ts:118` define `Pagina<T>`, mas `inqueritosService`, `laudosService`, `medidasService` e `notificacoesService` redeclaram `PaginaX`, além de `PaginaAuditoria` em `types/api.ts:174`. No backend, cada router declara o próprio `Pagina*Schema`.

**Padrão sugerido:** *Generic DTO*, com `Pagina[T]` (`BaseModel, Generic[T]`) no backend e `Pagina<T>` no frontend. **Justificativa:** o envelope `{itens, total, limit, offset}` é o mesmo em todas as listagens, e a troca no frontend é mecânica e sem risco.

---

## 7. Padrões de domínio

### P15 · Policy / RBAC (`Permissao`) — ✅ · ⚪ · R1

`domain/usuario/permissoes.py` mapeia permissão para papéis. Casos de uso chamam `ator.exigir(Permissao.X)` e routers usam `exigir_permissao(...)`. A duplicação R1 é intencional (defesa em profundidade).

### P16 · Specification (posse da ocorrência) — ❌ · 🟠 · R2

A regra "agente só acessa a própria ocorrência; delegado acessa todas" depende do **estado do agregado** (o autor), então não cabe no mapa `Permissao`. Ela está escrita à mão em:

```text
application/use_cases/ocorrencia/consultar_ocorrencias.py:88   (AGENTE e não é o autor → nega)
application/use_cases/ocorrencia/apreensoes.py:46              (mesma regra, cópia)
application/use_cases/ocorrencia/_mapeadores.py:20             (DELEGADO ou autor → vê dados sensíveis)
frontend/src/components/ocorrencias/ApreensoesAba.tsx          (mesma regra no frontend)
```

**Padrão sugerido:** *Specification* no domínio (`domain/ocorrencia/acesso.py` com `pode_acessar(ator_id, papel, ocorrencia)` e `pode_ver_sensiveis(...)`). **Justificativa:** é uma regra de negócio combinável, testável isoladamente e reutilizada em vários lugares. Uma especificação nomeada evita que uma das cópias seja afrouxada sem querer, o que nesse caso vira vazamento de dado sensível.

### P17 · State Machine declarativa — 🟡 · 🟢 · R0

`MaquinaEstados[S, Op]` governa Ocorrência, Inquérito, Medida Protetiva e Viatura. O **laudo pericial** continua fora: `domain/laudo/entity.py:110` e `:129` usam `if self.status != …` / `not in (…)` para `SOLICITADO → EM_ANALISE → CONCLUIDO`.

**Padrão sugerido:** levar a tabela de transições ao laudo. **Justificativa:** consistência. Uma transição nova passa a ser uma linha na tabela, e o erro devolvido (`TransicaoInvalidaError`) fica igual ao dos outros agregados.

### P18 · Mixin `Versionado` — ✅ · 🟢

Aplicado nas 5 entidades versionadas. Resta o atributo `CAMPO_ATUALIZACAO`, que existe porque Inquérito e Laudo usam `atualizado_em` e os demais `atualizada_em`. Unificar o nome da coluna (com migração) remove o `setattr` dinâmico.

### P19 · Strategy — 🟡 · 🟠 · R1

| Aplicação | Situação |
| :--- | :--- |
| Hash da narrativa (`domain/ocorrencia/hash_narrativa.py`) | ✅ canonicalizador por versão (`_conteudo_v1`, `_conteudo_v2`) num dicionário indexado pela versão gravada |
| Roteamento do simulador (`simulador/roteador.py`) | ✅ `RoteadorOSRM`, `RoteadorLinhaReta` |
| Destino da viatura (`simulador/resolvedor_destino.py`) | ✅ `ResolvedorDestinoRepositorios`, `ResolvedorDestinoSessao` |
| **Pontuação de conexões entre ocorrências** (`inquerito/buscar_conexoes.py`) | ❌ 7 funções `_pontuar_*` chamadas em sequência fixa, num caso de uso de 421 linhas |

O motor de conexões é a lógica de negócio mais rica do RF06 e hoje vive na camada de aplicação, sem as interfaces que o tornariam extensível. Há ainda uma cópia local de `_para_utc` (`buscar_conexoes.py:156`) que repete `domain/shared/tempo.para_utc`.

**Padrão sugerido:** *Strategy* (`CriterioConexao` com `avaliar(pivo, candidata) -> list[Motivo]`) num serviço de domínio `domain/inquerito/motor_conexoes.py`, como em `69e8d6c`. **Justificativa:** cada critério tem regra e peso próprios e muda de forma independente. Com Strategy, um critério novo é uma classe nova, sem editar os outros (OCP), cada critério ganha teste próprio, e a regra vai para o domínio, onde o `AGENTS.md` manda que ela fique.

### P20 · Parameter Object (`Parametros*`) — ❌ · 🟠 · R2

O `AGENTS.md` diz que parâmetros de heurística ajustados em conjunto (pesos, raios, janelas) devem ficar numa `@dataclass(frozen=True) Parametros...` no domínio. Hoje nenhuma existe:

| Heurística | Situação |
| :--- | :--- |
| Conexões (`buscar_conexoes.py:29-55`) | 18 constantes de módulo soltas na **aplicação** (`PESO_*`, `RAIO_*`, `JANELA_*`) |
| Áreas de risco (`calcular_areas_risco.py`) | **números mágicos** no meio do código: `1200.0` (raio de agrupamento, linha 79), `max(350.0, min(1500.0, …))` (linha 101), limiares `>= 2` / `>= 3`, `limit=500`, `timedelta(hours=24)` |
| Simulador | `SimuladorTelemetria.__init__` tem `passo_destino_metros=300.0` (`simulador_telemetria.py:85`), e `settings.py:62` define `35.0`; os testes rodam com um passo 8,5 vezes maior que o da produção |

**Padrão sugerido:** *Parameter Object* imutável no domínio (`ParametrosMotorConexoes`, `ParametrosAreasRisco`) com os valores atuais como padrão. No simulador, tirar os padrões do construtor para que o único valor seja o do `settings`. **Justificativa:** os pesos são calibrados juntos, e um objeto nomeado documenta a calibração, permite testar cenários com outra configuração e elimina os números mágicos proibidos pelo `AGENTS.md`. Valor padrão em dois lugares sempre diverge, como já aconteceu no simulador.

### P21 · Registry autorregistrável (eventos de auditoria) — ✅ · ⚪

`EventoAuditoria.__init_subclass__` registra cada subclasse concreta (~65 classes de evento em 11 módulos). `catalogo_eventos.py` garante o import dos módulos, e `GET /v1/auditoria/catalogo` expõe a lista. O padrão também valida o formato `dominio.acao` e impede duas classes com a mesma operação. É o melhor exemplo do sistema de padrão que se protege sozinho.

### P22 · Factory Method — ✅ · ⚪

Fábricas de evento por agregado (`ocorrencia_validada(...)`), `Evento.de(...)` nos eventos de auditoria, `Notificacao.criar(...)` (9 usos) e `montar_*` no composition root.

---

## 8. Eventos e tempo real

### P23 · Domain Events + Observer (Pub/Sub) — 🟡 · 🔴 · R2

**Implementado.** Há a porta `PublicadorEventos` e o adapter em memória com *fan-out* tolerante a falhas. O gerenciador de conexões WebSocket assina os eventos, e a audiência os filtra por papel e sigilo. Nos 11 casos de uso que publicam, a publicação vem **depois** do commit.

**Falta.**

1. **Tipos de evento são strings.** `EventoDominio.tipo: str`, e `dados: dict[str, Any]`. Os tipos aparecem nas fábricas de `domain/*/eventos.py`, em literais dentro dos casos de uso (`"ALERTA_CRITICIDADE"`, `"COMUNICACAO_INTERAGENCIAS_CRIADA"`), no `frozenset EVENTOS_OPERACIONAIS` e no dicionário `_REGRAS` de `websocket/audiencia.py`. A audiência **falha fechada**: um tipo que não está nas tabelas não é entregue a ninguém, sem erro.
2. **Publicação sem garantia.** Se o processo cair entre o commit e o `publicar`, o evento se perde.
3. **Publicador em memória.** Com mais de um worker do Uvicorn, os eventos não cruzam processos.

**Por que 🔴.** RF02 (despacho em tempo real) é escopo canônico do MVP, e os três pontos levam a eventos perdidos sem erro visível.

**Padrão sugerido:** curto prazo, um **Enum de tipos** (`TipoEvento(str, Enum)` em `domain/shared/eventos.py`) usado pelas fábricas e pela audiência, mais um teste que exige regra de audiência para todo membro. Médio prazo, um *Transactional Outbox* se o deploy tiver mais de um worker. **Justificativa:** o Enum transforma um erro silencioso em erro de import ou de teste a custo quase zero. O Outbox grava o evento na mesma transação do dado (aproveitando a UoW) e só o publica depois, eliminando a janela de perda. Um broker externo só se justifica com vários processos; antes disso seria complexidade sem ganho.

### P24 · Null Object — ❌ · 🟢

`registrar_ocorrencia_policial.py:53` aceita `publicador: PublicadorEventos | None = None` e testa o `None`. Um `PublicadorNulo` elimina o `Optional` e o ramo. O ganho isolado é pequeno; vale fazer junto com P11.

---

## 9. Adapters e infraestrutura

### P25 · Adapter — ✅ · ⚪

Cada tecnologia externa fica atrás de uma porta: `EnviadorEmailSMTP`, `HasherArgon2`, `ProvedorTokenJWT`, `CredencialDispositivoHMAC`, `ArmazenamentoDisco`, `LimitadorTentativasEmMemoria`, `RelogioSistema` e `RoteadorOSRM`.

### P26 · Exception Translation — ✅ · ⚪

`http/erros.py` traduz a hierarquia `DomainError` para status HTTP e corpo i18n (`detail`, `code`, `request_id`).

### P27 · Middleware / Chain of Responsibility — ✅ · ⚪

`RequestIdMiddleware` e CORS estão encadeados no `main.py`. O `request_id` aparece no log JSON e no corpo de erro.

### P28 · Template Method para tarefas periódicas — ❌ · 🟢 · R2

`SimuladorTelemetria`, `GeradorOcorrencias` e `OrquestradorDespacho` repetem o mesmo ciclo: `ligar()` com `asyncio.create_task`, `desligar()` com `Event` + `wait_for(shield(...))` + `cancel`, e `_loop()` com espera pelo intervalo. Só o `tick()` e as pré-condições mudam. Duas assinaturas já divergem: `SimuladorTelemetria.ligar` é síncrono e devolve `None`; os outros são `async` e devolvem `bool`.

**Padrão sugerido:** *Template Method* (`TarefaPeriodica` com ganchos `_tick()` e `_pode_ligar()`). **Justificativa:** desligamento correto de tarefas `asyncio` é sutil (cancelamento, *shield*, timeout), e escrevê-lo uma vez garante que as três tarefas param do mesmo jeito no *shutdown* (ver P03).

---

## 10. Frontend

### P29 · Context Provider — ✅ · ⚪

`AuthProvider`, `ThemeProvider` e `ToastProvider` expõem estado global.

### P30 · Observer de tempo real — 🟡 · 🟠 · R2

**Evoluiu.** `services/tempoRealService.ts` mantém **um único** `ClienteTempoReal` compartilhado. `assinarTempoReal()` registra assinantes de evento, reconexão e estado, abre a conexão na primeira assinatura e a fecha na última. `useTempoReal` e `useTempoRealListener` encapsulam esse controle. O problema de uma conexão por tela, criticidade 🔴 na análise anterior, foi resolvido.

**Falta.** Dois consumidores ainda fazem *polling* em vez de reagir ao evento: `NotificationBell.tsx:141` (a cada 15 s) e `Sidebar.tsx:221` (contador, a cada 30 s).

**Padrão sugerido:** completar o Observer, com sino e contador assinando os eventos de notificação pelo canal compartilhado e mantendo o *polling* só como recarga após reconexão. **Justificativa:** o canal já existe, então o *polling* é tráfego e atraso desnecessários, e o número exibido pode divergir do evento recebido segundos antes por outra parte da tela.

### P31 · Service Layer + Interceptor — ✅ · ⚪

Há um serviço por recurso sobre uma instância `axios` com interceptores (token, `Accept-Language`, 401 → sessão expirada).

### P32 · RBAC no frontend — 🟡 · 🟠 · R3

`useAuth().tem(...)` existe, mas as listas de papéis estão escritas em `App.tsx` (12 rotas `<RequireRole papeis=…>`), em `Sidebar.tsx` (14 chamadas `tem(`) e em outros 8 componentes ou páginas (`BuscaGlobal`, `ApreensoesAba`, `OcorrenciaDetalhe`, `FilaDelegadoPage`, `LaudosPage`, `EfetivoPage`, `ComunicacaoInteragenciasPage` …). Nada deriva do mapa `Permissao` do backend.

**Padrão sugerido:** uma *Policy* no cliente com fonte única (`PERMISSOES_TELA: Record<Rota, Papel[]>` consumido por `App.tsx` e `Sidebar.tsx`), idealmente alimentada pelo backend (`/v1/me` devolvendo as permissões do ator). **Justificativa:** quando rotas, menu e backend divergem, o usuário vê um menu que leva a um 403, ou deixa de ver uma tela a que tem direito. O backend continua bloqueando, por isso 🟠.

### P33 · Container/Presentational + Custom Hooks — 🟡 · 🟠 · R2

| Página | Linhas | `useState` |
| :--- | ---: | ---: |
| `InqueritosPage.tsx` | 1362 | 30 |
| `MedidasProtetivasPage.tsx` | 998 | 30 |
| `TrilhaAuditoriaPage.tsx` | 900 | 15 |
| `ComunicacaoInteragenciasPage.tsx` | 816 | 21 |
| `PainelTaticoPage.tsx` | 718 | 26 |

O ciclo "lista paginada + filtros + detalhe + modal de ação" se repete em cada página. **Padrão sugerido:** *Custom Hooks* (`usePaginacao`, `useRecurso`) com componentes de apresentação por aba. **Justificativa:** separar o estado (container) da marcação (apresentação) torna a lógica testável no Vitest sem DOM e reduz cada página a composição.

### P34 · Componente composto — 🟡 · 🟢 · R3

- **Modal:** existe `ConfirmDialog`, mas 9 arquivos montam o próprio *backdrop*, e só 4 têm `role="dialog"`. Isso afeta acessibilidade (foco preso, `Esc`, `aria-modal`).
- **Select:** `GlideSelect` (12 usos) e `SelectField` (1 uso) fazem o mesmo papel.

**Padrão sugerido:** um `<Modal>` composto (`Modal.Header`/`Body`/`Footer`) com foco preso e `Esc`, e remoção do `SelectField`. **Justificativa:** comportamento de acessibilidade escrito uma vez vale para todas as telas.

---

## 11. Testes

### P35 · Test Double compartilhado + testes de contrato — 🟡 · 🟢 · R2

`tests/fakes/` tem fakes compartilhadas para portas transversais e para os repositórios principais, além de `controle_versao.py`. Mesmo assim, **26 classes fake** continuam declaradas dentro de arquivos de teste, várias duplicando as compartilhadas: `RepoNotifFake` (3 cópias), `PublicadorFake`/`PubFake` (4), `RepoOcorrenciaFake`/`RepoOcFake` (3), `ArmazenamentoFake` (2), além de `RepoMedidaFake`, `RepoComFake` e `RepositorioInqueritoFake`.

Os testes de contrato (`tests/integration/contratos/`) rodam a mesma bateria contra a fake e o SQLAlchemy, mas só para ocorrência, viatura e auditoria. A reconciliação do merge mostrou o custo disso: o fake de laudo e inquérito não implementava `buscar_por_numero`/`buscar_por_referencia`, e nada acusou até a fake ser usada.

**Padrão sugerido:** *Contract Test* parametrizado para todo `Repositorio*` (fake × SQLAlchemy) e troca das fakes locais pelas compartilhadas. **Justificativa:** o teste de contrato é o que garante na prática o LSP exigido pelo `AGENTS.md`. Uma fake que diverge da porta faz os testes unitários passarem sobre um comportamento que a produção não tem.

---

## 12. Padrões sugeridos e justificativas

Resumo das recomendações, com o padrão escolhido, as alternativas descartadas e o motivo.

| Problema | Padrão recomendado | Alternativa descartada | Por que o recomendado |
| :--- | :--- | :--- | :--- |
| Sequência UoW → auditoria → commit → publicar repetida em 28 arquivos (P11, P05) | **Template Method** com evento de auditoria tipado como gancho | Decorator `@auditado`; Command Bus com *middlewares* | A sequência compartilha estado entre passos (agregado, estado anterior, instante); herança com ganchos expressa isso sem *magic*. Um bus é infraestrutura maior que o problema |
| Tuplas posicionais e arquivo de 1176 linhas no `di.py` (P02) | **Parameter Object** + **Provider Modules** | Framework de DI externo | O `Depends` do FastAPI já resolve o grafo; biblioteca nova fere a stack oficial do `AGENTS.md` |
| Eventos perdidos por string errada ou queda entre commit e publicação (P23) | **Enum de tipos** agora; **Transactional Outbox** depois | Broker (Redis/RabbitMQ) imediato | O Enum resolve a falha silenciosa a custo quase zero. O Outbox fecha a janela de perda reaproveitando a UoW. Broker só com vários workers |
| Motor de conexões monolítico na aplicação (P19) | **Strategy** + **Serviço de Domínio** | Cadeia de `if` parametrizada | Critérios independentes e extensíveis (OCP), testáveis um a um, e a regra fica no domínio |
| Pesos, raios e números mágicos (P20) | **Parameter Object** imutável no domínio | Variáveis no `settings.py` | São calibração de negócio, não configuração de ambiente; o `AGENTS.md` define esse lugar |
| Regra de posse da ocorrência copiada (P16) | **Specification** | Nova `Permissao` | Depende do estado do agregado (autor), o que o mapa de permissões não expressa |
| Portas que devolvem `dict`/entidade (P12) | **DTO** | Pydantic na aplicação | A aplicação não pode depender de Pydantic (contrato do `import-linter`); dataclass mantém a camada pura |
| Outputs montados em 3 ou 4 lugares (P13) | **Data Mapper** por pacote | Método `to_output()` na entidade | A entidade não pode conhecer DTOs de porta (direção das dependências) |
| 6 portas de numeração (P10) | **Porta única + Enum** | Manter por tipo | Formato é regra única; documento novo vira um membro de enum |
| Rotas e menu com papéis duplicados (P32) | **Policy com fonte única** (idealmente vinda do backend) | Manter listas sincronizadas manualmente | Três fontes para a mesma regra divergem com o tempo |
| Ciclo de vida das tarefas periódicas (P28) | **Template Method** (`TarefaPeriodica`) | Biblioteca de *scheduler* | Três tarefas simples; o problema é o desligamento correto, não o agendamento |
| Fakes divergindo das portas (P35) | **Contract Test** parametrizado | Mocks com `unittest.mock` | Mock não verifica o contrato; o teste de contrato garante o LSP |

---

## 13. Priorização

Ordem que combina criticidade, redundância e dependência entre os itens.

| Ordem | Item | Criticidade | Redundância | Justificativa |
| :-: | :--- | :-: | :-: | :--- |
| 1 | P05 + P11: UoW obrigatória e `ComandoAuditado` reescrito sobre eventos tipados, um pacote por PR | 🔴 / 🟠 | R3 | Fecha a atomicidade do RNF03 e recupera o principal ganho da Onda 2 sem perder os eventos tipados |
| 2 | P23: `TipoEvento` como Enum e teste de cobertura da audiência | 🔴 | R2 | Barato; elimina a perda silenciosa de eventos do RF02 |
| 3 | P02: `ContextoRevisao` tipado e providers por contexto (a parte de singletons, P03, já foi feita; ver §14) | 🔴 | R3 | Destrava as mudanças na aplicação e elimina a tupla posicional |
| 4 | P35: contrato de repositório para inquérito, laudo, medida, notificação e interagências | 🟢 | R2 | Rede de proteção antes de mexer nos repositórios e nas fakes |
| 5 | P12 + P13: DTOs e mappers de notificação, interagências, inteligência, medida e inquérito | 🟠 | R2 | Remove `dict` e entidades da borda |
| 6 | P19 + P20: motor de conexões no domínio com Strategy e `Parametros*`; áreas de risco sem números mágicos | 🟠 | R2 | Devolve a regra ao domínio e cumpre a regra de constantes do `AGENTS.md` |
| 7 | P16: especificação de posse da ocorrência | 🟠 | R2 | Local ao pacote de ocorrência |
| 8 | P32: fonte única de permissões de tela | 🟠 | R3 | Elimina a divergência entre rotas, menu e backend |
| 9 | P01: `http/schemas/` e contrato routers ↛ routers | 🟠 | R2 | Fecha a lacuna que o build não detecta |
| 10 | P30 + P33: sino e contador por evento; quebra das páginas grandes | 🟠 | R2 | Uma página por PR |
| 11 | P10, P14, P17, P18, P24, P28, P34, nome único `buscar_por_id` | 🟢 | — | Itens mecânicos, bons como aquecimento |

**Observação sobre o histórico.** Os itens 1, 5 e 6 têm implementação de referência no commit `de18f02` (Onda 2). O caminho mais barato é recuperar esses arquivos com `git show de18f02:<caminho>` e adaptá-los aos eventos de auditoria tipados e aos mappers de persistência que vieram da `dev`, em vez de reescrevê-los do zero.

---

## 14. Correções aplicadas

Registro das correções feitas a partir desta análise: o que mudou, como e por quê. Cada correção segue o roteiro de TDD do projeto (teste falhando pelo motivo certo → implementação → `scripts/verificar.sh`).

### 14.1 P03 · Singleton preguiçoso, thread-safe e com ciclo de vida

**Situação:** 🟡 · 🟠 → ✅ · ⚪

#### O problema

| Sintoma | Consequência |
| :--- | :--- |
| 11 adapters criados como variáveis de módulo no `di.py` (publicador, relógio, hasher, gerenciador de WebSockets, JWT, armazenamento, credencial HMAC, 3 limitadores, SMTP) | Importar o `di.py`, mesmo só para pegar uma fábrica, já criava todos os adapters |
| `simulador`, `gerador_ocorrencias` e `orquestrador_despacho` montados no import com `AsyncSessionLocal` | Tarefas de longa duração (com roteador OSRM e fábrica de sessões) criadas mesmo quando nunca seriam ligadas |
| Desligamento no `main.py` importando as três tarefas pelo nome e chamando `desligar()` em todas | O desligamento dependia de nomes de módulo e não sabia o que tinha sido criado; o resto dos singletons nunca era liberado |
| Estado de limitadores e publicador compartilhado entre aplicações no mesmo processo | Testes que sobem várias aplicações herdavam bloqueios de login e assinantes da anterior |

#### Como foi corrigido

1. **`infrastructure/singleton.py` (novo).** Classe genérica `Singleton[T]` que recebe uma fábrica e:
   - cria a instância **no primeiro uso**, não no import;
   - protege a criação com *double-checked locking* (`threading.Lock`), porque o FastAPI resolve dependências síncronas (`def get_*`) num **threadpool** e duas requisições simultâneas podem pedir a mesma instância antes de ela existir. Sem a trava, cada uma criaria a sua: um publicador sem o gerenciador de WebSockets assinado, por exemplo, faria eventos do RF02 sumirem;
   - expõe `criada`, `se_existir()` (consulta sem disparar a fábrica, usado no desligamento) e `redefinir()`.
2. **`infrastructure/di.py`.** O bloco de instâncias foi trocado por 14 objetos `Singleton` privados (`_relogio`, `_publicador`, `_simulador` …), reunidos no registro `SINGLETONS`. As fábricas `get_*` mantiveram nome e tipo de retorno (a porta) e passaram a devolver `_x()`, então routers, `Depends` e `dependency_overrides` não mudaram. Detalhes:
   - a assinatura do gerenciador de WebSockets no publicador (`publicador.assinar(gerenciador.transmitir)`) passou para dentro da fábrica `_criar_publicador`, então o *fan-out* existe sempre que o publicador existe;
   - `montar_simulador`, `montar_gerador`, `montar_orquestrador_despacho` e `_registrar_posicao` usam `get_relogio()`/`get_publicador()` no lugar das antigas variáveis globais;
   - funções novas: `redefinir_singletons()` e `encerrar_singletons()`, que desliga **só as tarefas que chegaram a ser criadas** (via `se_existir()`) e depois libera todos os singletons.
3. **`main.py` (lifespan).** O startup usa `get_gerador_ocorrencias()` quando o gerador está habilitado, e o shutdown chama `encerrar_singletons()`. O ciclo de vida fica explícito: criação no primeiro uso, encerramento quando a aplicação para.
4. **Testes.**
   - `tests/unit/infrastructure/test_singleton.py` (5 testes): criação preguiçosa, mesma instância, 16 threads concorrentes criando uma única instância, `redefinir` e `se_existir`;
   - `tests/unit/infrastructure/test_di_singletons.py` (6 testes): importar o `di` num processo limpo não cria nenhum singleton; o módulo não expõe mais instâncias globais; cada `get_*` devolve sempre a mesma instância; o publicador entrega eventos ao gerenciador de conexões; `encerrar_singletons` desliga e libera; o `lifespan` da aplicação encerra os singletons;
   - `tests/integration/test_gerador_ocorrencias.py`: a leitura de `di.gerador_ocorrencias` passou a ser `di.get_gerador_ocorrencias()`.

#### Por que este desenho

| Alternativa | Por que não |
| :--- | :--- |
| `app.state` preenchido no *lifespan* (sugestão original) | Os `get_*` são chamados também fora de requisição: nas fábricas `montar_*` das tarefas de longa duração, no WebSocket e em testes que chamam a fábrica direto. Ler `app.state` exigiria passar `Request` a dezenas de fábricas e mudaria assinaturas usadas em `Depends` e `dependency_overrides`. O `Singleton` dá o mesmo ciclo de vida explícito (encerrado no *lifespan*) sem mudar nenhuma assinatura pública |
| `functools.cache` nas fábricas | Não é seguro sob concorrência: duas threads que erram o cache ao mesmo tempo executam a fábrica duas vezes e entregam instâncias diferentes. Também não oferece "consultar sem criar", necessário para desligar só o que existe |
| Metaclasse ou `__new__` nos adapters | Espalharia a política de instância única pelos adapters, que deixariam de ser classes comuns e testáveis isoladamente. A decisão de "um por processo" é do composition root, onde o `AGENTS.md` manda concentrar a instanciação |

O padrão continua sendo **Singleton**: uma instância por processo, com ponto de acesso global (`get_*`). As diferenças em relação à versão anterior são a criação preguiçosa e segura sob concorrência e um ciclo de vida que se pode observar (`SINGLETONS`, `criada`) e encerrar (`encerrar_singletons`).

#### Validação

- 11 testes novos: falharam antes da mudança pelos motivos certos (instâncias globais presentes, funções de ciclo de vida inexistentes) e passam depois;
- `scripts/verificar.sh` completo verde: import-linter (4 contratos, 0 violações), ruff, migrações, 1110 testes com E2E e cobertura de 97,23% com piso por arquivo, `tsc`, Vitest, build e `npm audit`;
- backend real (`uv run uvicorn --app-dir src main:app`) contra o PostgreSQL: `/health` com `db: up`, login respondendo, e encerramento com o log `SGOPI Sentinela encerrando` sem erros.

#### Arquivos alterados

| Arquivo | Mudança |
| :--- | :--- |
| `backend/src/infrastructure/singleton.py` | Novo: `Singleton[T]` |
| `backend/src/infrastructure/di.py` | Instâncias de módulo → `Singleton`; `SINGLETONS`, `redefinir_singletons`, `encerrar_singletons` |
| `backend/src/main.py` | *Lifespan* usa `get_gerador_ocorrencias()` e `encerrar_singletons()` |
| `backend/tests/unit/infrastructure/test_singleton.py` | Novo |
| `backend/tests/unit/infrastructure/test_di_singletons.py` | Novo |
| `backend/tests/integration/test_gerador_ocorrencias.py` | Acesso pela fábrica em vez da variável de módulo |
