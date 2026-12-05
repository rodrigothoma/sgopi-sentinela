# Análise de Padrões de Projeto — SGOPI Sentinela (16/11/2026)

> **Substituído** por [`ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md`](ANALISE_PADROES_DE_PROJETO_POS_MERGE_2026-11-16.md), que retrata o código depois da reconciliação do merge com a `dev`. Este documento fica como registro do estado da Onda 2.

**Escopo:** `backend/src/` (275 arquivos Python, ~19 mil linhas sem migrações), `backend/tests/` e `frontend/src/` (130 arquivos, ~15,6 mil linhas TS/TSX), no estado da branch `matheus-Fastapi` após a Onda 2 (`c9ed4b7`).

**Objetivo:** identificar os padrões de projeto **aplicados** e **parcialmente aplicados**, medir onde a aplicação ficou incompleta e classificar cada achado por **criticidade** e **redundância**.

**Relação com outros documentos:** complementa a [`ANALISE_CRITICA_2026-11-08.md`](ANALISE_CRITICA_2026-11-08.md) (erros, segurança) e o [`PLANO_REFATORACAO_2026-11.md`](PLANO_REFATORACAO_2026-11.md) (ondas). Quando um achado já tem item no plano, a referência aparece na coluna **Plano**. Os achados sem referência são novos.

---

## Sumário

1. [Método e escalas](#1-método-e-escalas)
2. [Visão geral](#2-visão-geral)
3. [Padrões arquiteturais](#3-padrões-arquiteturais)
4. [Padrões de persistência](#4-padrões-de-persistência)
5. [Padrões da camada de aplicação](#5-padrões-da-camada-de-aplicação)
6. [Padrões de domínio](#6-padrões-de-domínio)
7. [Eventos e tempo real](#7-eventos-e-tempo-real)
8. [Adapters e infraestrutura](#8-adapters-e-infraestrutura)
9. [Frontend](#9-frontend)
10. [Testes](#10-testes)
11. [Mapa de redundância](#11-mapa-de-redundância)
12. [Priorização](#12-priorização)

---

## 1. Método e escalas

### 1.1 Como a varredura foi feita

Leitura dos blocos centrais (`domain/shared/*`, `application/use_cases/_base.py`, `infrastructure/di.py`, repositórios, `websocket/audiencia.py`, `services/tempoRealService.ts`, `App.tsx`, `Sidebar.tsx`) e contagens por `grep` para medir a adoção de cada padrão: quantos módulos usam o bloco reutilizável e quantos ainda repetem o código à mão. Os números citados vêm dessas contagens e podem variar em ±1 conforme o critério de busca.

### 1.2 Situação do padrão

| Símbolo | Situação | Critério |
| :---: | :--- | :--- |
| ✅ | **Aplicado** | O padrão existe e é usado em todos (ou quase todos) os pontos onde cabe |
| 🟡 | **Parcial** | O padrão existe, mas parte dos pontos onde caberia ainda repete o código à mão, ou a implementação tem uma falha estrutural |
| ❌ | **Ausente** | O código mostra o problema que o padrão resolve, mas o padrão não foi aplicado |

### 1.3 Criticidade

Mede o **risco de deixar como está**: o que pode quebrar e onde.

| Nível | Critério (basta um) |
| :---: | :--- |
| 🔴 **Alta** | Pode causar defeito de correção ou segurança (concorrência, transação, permissão, evento perdido), ou trava a evolução de muitos módulos |
| 🟠 **Média** | Causa divergência provável entre cópias, dificulta testes ou deixa regra de negócio fora do lugar, sem defeito imediato |
| 🟢 **Baixa** | Custo de manutenção ou legibilidade, sem risco funcional |
| ⚪ **Informativa** | Padrão bem aplicado, registrado como referência |

> A criticidade é diferente do **nível de impacto** do plano (§1.1 do `PLANO_REFATORACAO`), que mede o risco **da mudança**. Um achado de criticidade alta pode exigir uma mudança de impacto baixo, e vice-versa.

### 1.4 Redundância

Mede **quantas cópias** do mesmo código ou da mesma regra existem.

| Nível | Critério |
| :---: | :--- |
| **R3 — Alta** | 5 ou mais cópias, ou a mesma regra mantida em camadas diferentes (backend × frontend) |
| **R2 — Média** | 3 ou 4 cópias |
| **R1 — Baixa** | 2 cópias |
| **R0 — Nenhuma** | Fonte única |

---

## 2. Visão geral

| # | Padrão | Onde | Situação | Criticidade | Redundância | Plano |
| :-: | :--- | :--- | :-: | :-: | :-: | :--- |
| P01 | Arquitetura Hexagonal (Ports & Adapters) | backend inteiro | 🟡 | 🟠 | R2 | Onda 3 (contratos) |
| P02 | Composition Root / Injeção de Dependência | `infrastructure/di.py` | 🟡 | 🔴 | R3 | Onda 3 |
| P03 | Singleton de módulo | `di.py` | 🟡 | 🟠 | R0 | Onda 3 |
| P04 | Repository | `adapters/outbound/persistence/` | ✅ | ⚪ | R0 | — |
| P05 | Unit of Work | porta + adapter SQLAlchemy | ✅ | ⚪ | R3 (uso) | — |
| P06 | Optimistic Offline Lock (`Versionado` + verificação no repositório) | domínio ✅ / persistência | 🟡 | 🔴 | R3 | Onda 3 |
| P07 | Data Mapper (persistência) | `persistence/mappers/` | 🟡 | 🟠 | R3 | Onda 3 |
| P08 | Template Method (`ComandoAuditado`) | `application/use_cases/_base.py` | 🟡 | 🟠 | R3 | **novo** (extensão) |
| P09 | DTO (entrada/saída das portas) | `ports/inbound/` | ✅ | ⚪ | R0 | — |
| P10 | DTO genérico de paginação | routers + `services/*.ts` | ❌ | 🟢 | R3 | Onda 3 / 4 |
| P11 | Data Mapper (aplicação) | `use_cases/*/_mapeadores.py` | ✅ | ⚪ | R0 | — |
| P12 | Policy / RBAC (`Permissao`) | backend | ✅ | ⚪ | R1 | — |
| P13 | Specification (posse da ocorrência) | casos de uso de ocorrência | ❌ | 🟠 | R2 | **novo** |
| P14 | State Machine declarativa | 4 agregados | 🟡 | 🟢 | R0 | **novo** (laudo) |
| P15 | Mixin de comportamento (`Versionado`) | 5 entidades | 🟡 | 🟢 | R0 | Onda 3 (nome do campo) |
| P16 | Strategy | motor de conexões, hash, roteador, resolvedor | ✅ | ⚪ | R1 | — |
| P17 | Parameter Object | `Parametros*` no domínio | 🟡 | 🟠 | R1 | Onda 3 (simulador) |
| P18 | Registry / Catálogo (Enum) | auditoria, numeração, audiência | 🟡 | 🟠 | R2 | **novo** (eventos) |
| P19 | Factory Method | eventos, `Notificacao.criar`, `montar_*` | ✅ | ⚪ | R0 | — |
| P20 | Domain Events + Observer (Pub/Sub) | `PublicadorEventos` | 🟡 | 🔴 | R2 | Análise crítica 7.3 |
| P21 | Null Object | publicador opcional | ❌ | 🟢 | R0 | Análise crítica 7.2 |
| P22 | Adapter (tecnologias externas) | SMTP, Argon2, JWT, HMAC, disco, OSRM | ✅ | ⚪ | R0 | — |
| P23 | Exception Translation | `adapters/inbound/http/erros.py` | ✅ | ⚪ | R0 | — |
| P24 | Middleware / Chain of Responsibility | `RequestIdMiddleware`, CORS | ✅ | ⚪ | R0 | — |
| P25 | Template Method (tarefa periódica) | simulador, gerador, orquestrador | ❌ | 🟢 | R2 | **novo** |
| P26 | Context Provider (React) | `useAuth`, `useTheme`, `useToast` | ✅ | ⚪ | R0 | — |
| P27 | Observer de tempo real no frontend | `useTempoReal` + polling | 🟡 | 🔴 | R2 | Onda 4 |
| P28 | Service Layer + Interceptor (HTTP) | `services/*.ts`, `api.ts` | ✅ | ⚪ | R0 | — |
| P29 | RBAC no frontend | `App.tsx`, `Sidebar.tsx` | 🟡 | 🟠 | R3 | Análise crítica 7.7 |
| P30 | Container/Presentational + Custom Hooks | páginas | 🟡 | 🟠 | R2 | Onda 4 |
| P31 | Componente composto (`Modal`, `Select`) | `components/common` | 🟡 | 🟢 | R3 | Onda 4 |
| P32 | Test Double compartilhado | `tests/fakes/` | 🟡 | 🟢 | R2 | Onda 5 |

**Totais (32 padrões):** 12 aplicados (✅), 16 parciais (🟡), 4 ausentes onde caberiam (❌). Criticidade: 4 🔴, 9 🟠, 7 🟢, 12 ⚪.

---

## 3. Padrões arquiteturais

### P01 · Arquitetura Hexagonal — 🟡 · Criticidade 🟠 · Redundância R2

**O que está aplicado.** As cinco camadas (`domain`, `application/use_cases`, `application/ports`, `adapters`, `infrastructure`) existem e quatro contratos do `import-linter` (`backend/pyproject.toml:59-110`) protegem a direção das dependências: domínio puro, aplicação só vê domínio, ordem de camadas e adapters de entrada sem ORM. Há 28 portas de entrada e 23 de saída, todas `abc.ABC`.

**O que falta.**

| Desvio | Evidência | Efeito |
| :--- | :--- | :--- |
| Routers importam outros routers | 7 imports em `v1/` (`despacho_router` usa `_detalhe` e `_schema` privados de `ocorrencias_router` e `viaturas_router`; `ocorrencias_router` importa de `apreensoes_router`; `evidencias_router`, `revisao_router` e `ocorrencias_publico_router` importam de `ocorrencias_router`) | Acoplamento lateral entre adapters; risco de import circular; funções privadas (`_`) usadas como API |
| Simulador classificado como adapter de **entrada**, mas monta repositórios e resolve destinos | `adapters/inbound/simulador/resolvedor_destino.py` e `montar_simulador` em `di.py` | A camada mistura papel de driver (dispara casos de uso) com papel de driven (lê repositórios) |
| Contratos ausentes no `import-linter` | http ↛ simulador, outbound ↛ inbound, routers ↛ routers | Os desvios acima não quebram o build |

**Recomendação.** Extrair schemas e conversores compartilhados para `adapters/inbound/http/schemas/` e `conversores.py`, e só então adicionar o contrato "routers ↛ routers" (plano, Onda 3).

### P02 · Composition Root / Injeção de Dependência — 🟡 · Criticidade 🔴 · Redundância R3

**O que está aplicado.** `infrastructure/di.py` é o único ponto que instancia adapters, como exige o `AGENTS.md`. Casos de uso recebem portas pelo construtor e o FastAPI resolve o grafo via `Depends`.

**O que falta.**

| Problema | Evidência |
| :--- | :--- |
| Arquivo único de 1117 linhas, com ~90 funções `get_*` | `di.py` |
| Agrupamento de dependências por **tupla posicional sem tipo** | `_deps_revisao` (`di.py:418`) devolve `(repositorio, uow, relogio, auditoria, publicador)` e 13 fábricas fazem `*deps`; `get_corrigir_ocorrencia` desempacota e descarta o publicador (`di.py:453-455`). Trocar a ordem de um parâmetro de construtor não é detectado pelo `mypy` |
| Fábricas de repositório idênticas | 13 funções `get_repositorio_*(session=Depends(get_session))` com uma linha cada |
| `**kw` sem tipo nas fábricas de longa duração | `montar_simulador`, `montar_gerador`, `montar_orquestrador_despacho` lêem `kw.get("x", settings.x)` para cada parâmetro |
| Fábrica do orquestrador entrega tupla de 7 posições | `async with self._fabrica() as (_, _, _, _, _, ator_operador, ator_delegado)` em `orquestrador_despacho.py:124` |

**Por que 🔴.** Todo caso de uso novo passa por este arquivo; a tupla posicional faz um erro de ordem de argumentos virar defeito em produção (ex.: relógio no lugar da auditoria), e o crescimento linear já ultrapassou o tamanho que uma pessoa revisa com segurança.

**Recomendação.** *Parameter Object* tipado (`@dataclass ContextoRevisao`) no lugar das tuplas e *Module/Provider* por pacote (`infrastructure/providers/ocorrencia.py`, `.../despacho.py` …), conforme a Onda 3. Para o orquestrador, um `ContextoOrquestrador` nomeado.

### P03 · Singleton de módulo — 🟡 · Criticidade 🟠 · Redundância R0

`di.py:230-250` cria no **import** o publicador, relógio, gerenciador de conexões, JWT, armazenamento, limitadores e o cliente SMTP; `di.py:623`, `672` e `741` montam o simulador, o gerador e o orquestrador também no import, com `AsyncSessionLocal`. O padrão funciona (instância única por processo), mas tem efeito colateral de import: qualquer teste que importe `di` cria engine e objetos de longa duração. **Recomendação:** criar os singletons no `lifespan` do `main.py` e guardá-los em `app.state` (plano, Onda 3).

---

## 4. Padrões de persistência

### P04 · Repository — ✅ · ⚪

Nove repositórios SQLAlchemy implementam portas `Repositorio*` de `application/ports/outbound/`. As fakes em `tests/fakes/` honram os mesmos contratos (LSP), e há bateria de contrato em `tests/integration/contratos/`.

### P05 · Unit of Work — ✅ · ⚪ · Redundância de uso R3

A porta `UnidadeDeTrabalho` é um gerenciador de contexto assíncrono (`__aenter__`/`__aexit__`) com `commit`/`rollback`, e desde a Onda 2 é obrigatória. O padrão está correto; a redundância está no **uso**: 34 blocos `async with self._uow:` terminam com `await self._uow.commit()` escrito à mão. Ver P08.

### P06 · Optimistic Offline Lock — 🟡 · Criticidade 🔴 · Redundância R3

**Domínio (✅).** O mixin `Versionado` (`domain/shared/versionado.py`) centraliza `versao += 1` em `_tocar()`; 5 entidades o usam.

**Persistência (🟡).** A verificação da versão é **copiada** em 5 repositórios, com o mesmo corpo e só a mensagem diferente:

```text
viatura_repositorio_sqlalchemy.py:48       ocorrencia_repositorio_sqlalchemy.py:63
medida_protetiva_repositorio_sqlalchemy.py:31  inquerito_repositorio_sqlalchemy.py:36
laudo_repositorio_sqlalchemy.py:31
```

Cada cópia repete `select(Model.versao).with_for_update()`, o dicionário `_versoes_carregadas` e a condição `versao_banco != esperada or entidade.versao < versao_banco`.

**Por que 🔴.** É o mecanismo que impede que duas pessoas sobrescrevam uma à outra (RNF03). Uma correção feita em uma cópia e esquecida nas outras deixa um agregado sem proteção, e o defeito só aparece sob concorrência real, onde testes unitários não chegam.

**Recomendação.** *Template Method* genérico `RepositorioVersionadoSQLAlchemy[M, E]` com `_verificar_versao` e `_versoes_carregadas` na base, e a bateria de contrato estendida a inquérito, laudo e medida antes da troca (plano, Onda 3, 🔴).

### P07 · Data Mapper (persistência) — 🟡 · Criticidade 🟠 · Redundância R3

Só **2 de 9** repositórios têm mapper dedicado (`mappers/ocorrencia_mapper.py`, `mappers/viatura_mapper.py`). Nos demais, `salvar()` copia campo a campo duas vezes (criação e atualização), e a leitura faz a conversão inversa no próprio repositório. Atribuições `existente.campo = entidade.campo` contadas: medida 12, laudo 9, inquérito 8.

Risco concreto: um campo novo na entidade entra na criação e é esquecido na atualização (ou vice-versa), e o valor é perdido em silêncio. **Recomendação:** um mapper por agregado, com `para_modelo`/`atualizar_modelo`/`para_entidade` e os helpers `aware_opcional()`/`enum_ou_padrao()` (plano, Onda 3). Pode ser feito junto com P06, repositório a repositório.

---

## 5. Padrões da camada de aplicação

### P08 · Template Method (`ComandoAuditado`) — 🟡 · Criticidade 🟠 · Redundância R3

**O que está aplicado.** `application/use_cases/_base.py` fixa a sequência autorizar → carregar → estado antes → aplicar → salvar → auditar → efeitos → **commit** → publicar → saída. É bem desenhado: os ganchos obrigatórios são `@abstractmethod`, e eventos só saem depois do commit.

**Adoção.** Usado em 5 módulos (`ocorrencia/_decisao.py`, `medida_protetiva/_comum.py`, `laudo/anexar_laudo.py`, `inquerito/consultar_inqueritos.py`, `usuario/gerir_usuarios.py`). Outros **22 arquivos** montam `RegistroAuditoria(...)` à mão e repetem o bloco UoW + auditoria + commit + publicação (27 construções de `RegistroAuditoria` fora da base).

| Grupo | Arquivos | Encaixa no template atual? |
| :--- | :--- | :--- |
| Alteram agregado existente | `viatura/gerir_viaturas.py` (`AlterarSituacaoViatura`), `ocorrencia/corrigir_ocorrencia.py`, `ocorrencia/redefinir_prioridade.py`, `ocorrencia/apreensoes.py` (movimentar custódia), `inquerito/vincular_ocorrencias.py`, `despacho/encerrar_ocorrencia.py` | **Sim**: carregam, aplicam, salvam e auditam |
| Criam agregado | `CadastrarViatura`, `registrar_ocorrencia_policial.py`, `instaurar_inquerito.py`, `solicitar_laudo.py`, `conceder_medida.py`, `despachar_viatura.py`, `gerir_comunicacoes.py` | Não: falta uma variante sem `_carregar` |
| Auditam leitura ou acesso | `acessar_evidencia.py`, `baixar_laudo.py`, `autenticar_documento.py`, `registrar_exportacao.py`, `autenticar_usuario.py` | Não: não há agregado alterado |
| Varredura ou lote | `emitir_alerta_vencimento.py`, `alertas_criticidade.py`, `registrar_posicao_viatura.py` | Não |

Exemplo direto — `AlterarSituacaoViatura` (`viatura/gerir_viaturas.py:46-66`) reproduz o template inteiro à mão, inclusive a regra "publicar depois do commit".

**Por que 🟠.** A ordem auditar → commit → publicar foi justamente a origem do defeito E-02 da análise crítica. Cada cópia manual é um lugar onde essa ordem pode ser quebrada de novo.

**Recomendação.** (1) Migrar os 6 comandos do primeiro grupo para `ComandoAuditado`. (2) Criar `ComandoCriacaoAuditado[E, I, S]` (mesmo esqueleto, gancho `_criar` no lugar de `_carregar` + `_aplicar`) para o segundo grupo. (3) Para o terceiro, um helper `auditar_acesso(...)` basta; não vale um template.

### P09 · DTO nas portas de entrada — ✅ · ⚪

Todas as portas de entrada usam dataclasses `*Input`/`*Output`; a Onda 2 eliminou as 9 assinaturas com `dict` ou entidade.

### P10 · DTO genérico de paginação — ❌ · Criticidade 🟢 · Redundância R3

| Camada | Cópias |
| :--- | :--- |
| Backend, routers | `PaginaLaudosSchema`, `PaginaMedidasSchema`, `PaginaInqueritosSchema`, `PaginaOcorrenciasSchema` |
| Backend, aplicação | `PaginaOcorrenciasOutput` (e equivalentes por pacote) |
| Frontend | `types/api.ts:118` já define `Pagina<T>`, mas `inqueritosService`, `laudosService`, `medidasService` e `notificacoesService` redeclaram `PaginaX` |

**Recomendação.** `Pagina[T]` genérico (Pydantic `BaseModel, Generic[T]`) no backend e uso de `Pagina<T>` nos serviços do frontend. A troca no frontend é mecânica e sem risco.

### P11 · Data Mapper (aplicação) — ✅ · ⚪

`_mapeadores.py` por pacote (`ocorrencia`, `viatura` …) monta os Outputs a partir das entidades num lugar só.

---

## 6. Padrões de domínio

### P12 · Policy / RBAC (`Permissao`) — ✅ · ⚪ · Redundância R1

`domain/usuario/permissoes.py` mapeia `Permissao → papéis`. Casos de uso chamam `ator.exigir(Permissao.X)` (34 pontos) e routers usam `exigir_permissao(Permissao.X)` (49 pontos). As tuplas de papéis soltas foram zeradas na Onda 1. A redundância R1 é intencional (defesa em profundidade: borda + caso de uso).

### P13 · Specification (posse da ocorrência) — ❌ · Criticidade 🟠 · Redundância R2

A regra "agente só mexe na própria ocorrência; delegado mexe em todas" continua escrita com `ator.papel == Papel...` em três lugares, fora do mapa de permissões:

```text
application/use_cases/ocorrencia/_comum.py:32       (AGENTE e não é o autor → nega)
application/use_cases/ocorrencia/apreensoes.py:44   (mesma regra, cópia)
application/use_cases/ocorrencia/_mapeadores.py:20  (DELEGADO ou autor → vê dados sensíveis)
```

O frontend repete a mesma regra em `components/ocorrencias/ApreensoesAba.tsx:112-114`.

**Recomendação.** Uma especificação no domínio, p.ex. `domain/ocorrencia/acesso.py` com `pode_alterar(ator_id, papel, ocorrencia)` e `pode_ver_sensiveis(...)`, usada pelos três pontos. Fica no domínio porque depende do estado do agregado (o autor), o que o mapa `Permissao` não expressa.

### P14 · State Machine declarativa — 🟡 · Criticidade 🟢 · Redundância R0

`MaquinaEstados[S, Op]` (`domain/shared/maquina_estados.py`) governa Ocorrência, Inquérito, Medida Protetiva e Viatura. **Laudo pericial ficou de fora**: `domain/laudo/entity.py:110` e `:129` usam `if self.status != ...` / `not in (...)` para as transições `SOLICITADO → EM_ANALISE → CONCLUIDO`. É o único agregado com status que não usa a tabela. Mudança pequena e local.

### P15 · Mixin `Versionado` — 🟡 · Criticidade 🟢

Aplicado em 5 entidades. O mixin precisa do atributo de classe `CAMPO_ATUALIZACAO` porque Inquérito e Laudo usam `atualizado_em` e os demais `atualizada_em` — a variação existe só por herança das colunas. Unificar o nome (com migração) remove o `setattr` dinâmico (plano, Onda 3, item "vindo da Onda 1").

### P16 · Strategy — ✅ · ⚪ · Redundância R1

| Aplicação | Estratégias |
| :--- | :--- |
| Motor de conexões (`domain/inquerito/motor_conexoes.py`) | `CriterioConexao` + 7 critérios (envolvidos, natureza, tipificação, itens apreendidos, área de risco, proximidade, correlação temporal) |
| Hash da narrativa (`domain/ocorrencia/hash_narrativa.py`) | Canonicalizador por versão (`_conteudo_v1`, `_conteudo_v2`), com versão gravada em `hash_versao` |
| Roteamento do simulador (`simulador/roteador.py`) | `RoteadorOSRM`, `RoteadorLinhaReta` |
| Destino da viatura (`simulador/resolvedor_destino.py`) | `ResolvedorDestinoRepositorios`, `ResolvedorDestinoSessao` |

**Redundância R1:** `montar_simulador` (`di.py:586-591`) define a closure `destino_de`, que repete a lógica de `ResolvedorDestino` (ordem ativa → ocorrência → coordenada) em vez de usar a estratégia já injetada no mesmo construtor. São dois caminhos para a mesma pergunta (achado A-03 da análise crítica).

### P17 · Parameter Object — 🟡 · Criticidade 🟠 · Redundância R1

`ParametrosMotorConexoes` e `ParametrosAreasRisco` são `@dataclass(frozen=True)` no domínio — exatamente o padrão do `AGENTS.md`. O simulador, porém, tem os valores em dois lugares e **divergentes**: `SimuladorTelemetria.__init__` declara `passo_destino_metros: float = 300.0` (`simulador_telemetria.py:85`) enquanto `settings.py:62` define `35.0`. Hoje o `di.py` sempre passa o valor do settings, então o padrão do construtor só vale em testes — que portanto rodam com um passo 8,5× maior que a produção.

### P18 · Registry / Catálogo — 🟡 · Criticidade 🟠 · Redundância R2

| Catálogo | Situação |
| :--- | :--- |
| Auditoria (`OperacaoAuditada`, `EntidadeAuditada`) | ✅ Enum, formato `dominio.acao` |
| Numeração (`TipoNumeracao` + `formatar_numero`) | ✅ uma porta no lugar de seis |
| Audiência de eventos (`websocket/audiencia.py`) | 🟡 tipos de evento são **strings** |

Os tipos de evento existem em três lugares sem fonte única: as fábricas em `domain/*/eventos.py` (`"OcorrenciaValidada"` …), o `frozenset EVENTOS_OPERACIONAIS` com 13 strings e o dicionário `_REGRAS` com mais 4. Como a audiência **falha fechada** (tipo desconhecido não é entregue a ninguém), um erro de digitação ou um evento novo esquecido no conjunto **some em silêncio**. **Recomendação:** `TipoEvento(str, Enum)` em `domain/shared/eventos.py`, usado pelas fábricas e pela audiência, e um teste que exige regra para todo membro do enum.

### P19 · Factory Method — ✅ · ⚪

Fábricas de eventos por agregado (`ocorrencia_validada(...)`, `ordem_de_despacho_criada(...)`), `Notificacao.criar(...)` (5 chamadas) e `montar_simulador`/`montar_gerador`/`montar_orquestrador_despacho` no composition root.

---

## 7. Eventos e tempo real

### P20 · Domain Events + Observer (Pub/Sub) — 🟡 · Criticidade 🔴 · Redundância R2

**O que está aplicado.** Porta `PublicadorEventos`, adapter `PublicadorEventosEmMemoria` (fan-out com `asyncio.gather`, falha de um assinante não derruba os outros), gerenciador de conexões WebSocket como assinante e filtro de audiência por papel/sigilo.

**O que falta.**

1. **Publicação após commit sem garantia.** O `ComandoAuditado` publica depois do commit, mas se o processo cair entre os dois o evento se perde, e os casos de uso fora do template (P08) publicam cada um do seu jeito. Para notificações isso é aceitável (o REST recarrega); para despacho, o painel tático pode ficar desatualizado até a próxima reconexão.
2. **`EventoDominio.tipo: str` e `dados: dict[str, Any]`** — sem tipo próprio por evento, a audiência lê `evento.dados.get("papel_destinatario")` e `evento.dados.get("dados")` aninhado (`audiencia.py:57`), um contrato implícito entre quem cria e quem filtra.
3. **Publicador em memória** — com mais de um worker do Uvicorn, um evento publicado no worker A não chega aos WebSockets do worker B.

**Por que 🔴.** RF02 (despacho em tempo real) é escopo canônico do MVP, e os três pontos levam a eventos perdidos sem erro visível.

**Recomendação.** Curto prazo: `TipoEvento` (P18) e publicação centralizada (P08). Médio prazo: *Transactional Outbox* (tabela append-only lida por um despachante) ou adapter de broker na mesma porta, se o deploy tiver mais de um worker.

### P21 · Null Object — ❌ · Criticidade 🟢

`ComandoAuditado` aceita `publicador: PublicadorEventos | None = None` e testa `if self._publicador is None` (`_base.py:116`). Um `PublicadorNulo` elimina o ramo e o `Optional`. Baixo valor isolado; faça junto com P08.

---

## 8. Adapters e infraestrutura

### P22 · Adapter — ✅ · ⚪

Cada tecnologia externa tem um adapter atrás de porta: `EnviadorEmailSMTP`, `HasherArgon2`, `ProvedorTokenJWT`, `CredencialDispositivoHMAC`, `ArmazenamentoDisco`, `LimitadorTentativasEmMemoria`, `RelogioSistema`, `RoteadorOSRM`. Pontos de troca limpos.

### P23 · Exception Translation — ✅ · ⚪

`adapters/inbound/http/erros.py` traduz a hierarquia `DomainError` (`CampoObrigatorioError`, `ValorInvalidoError`, `TransicaoInvalidaError`, `EntidadeNaoEncontradaError`, `ConflitoError` …) para status HTTP e corpo i18n padronizado (`detail`, `code`, `request_id`). Casos de uso não conhecem HTTP.

### P24 · Middleware / Chain of Responsibility — ✅ · ⚪

`RequestIdMiddleware` e CORS encadeados em `main.py:60-68`. O `request_id` aparece no corpo de erro e o frontend o mostra ao usuário (`api.ts:39`).

### P25 · Template Method para tarefas periódicas — ❌ · Criticidade 🟢 · Redundância R2

`SimuladorTelemetria`, `GeradorOcorrencias` e `OrquestradorDespacho` repetem o mesmo ciclo de vida: `ligado`, `status()`, `ligar()` com `asyncio.create_task`, `desligar()` com `Event` + `wait_for(shield(...), 2.0)` + `cancel`, e `_loop()` com `wait_for(event.wait(), timeout=intervalo)`. As diferenças estão só no `tick()` e nas pré-condições de `ligar()`. Uma base `TarefaPeriodica` com ganchos `tick()` e `_pode_ligar()` remove ~40 linhas por cópia e garante o mesmo comportamento de desligamento. Bom item 🟢 de aquecimento, desde que feito depois do item do plano que remove os padrões duplicados dos construtores (P17).

### Uso de `assert` em fluxo de produção (relacionado)

`application/use_cases/auth/autenticar_usuario.py:71` e `simulador/roteador.py:78-83` usam `assert` para validar dados; com `python -O` as verificações somem. No roteador, a resposta inválida do OSRM deveria lançar `ErroRoteamento` (já existe). Achado E-11 da análise crítica, ainda aberto.

---

## 9. Frontend

### P26 · Context Provider — ✅ · ⚪

`AuthProvider`, `ThemeProvider` e `ToastProvider` (`hooks/useAuth.tsx`, `useTheme.tsx`, `useToast.tsx`) expõem estado global por contexto.

### P27 · Observer de tempo real — 🟡 · Criticidade 🔴 · Redundância R2

`ClienteTempoReal` (`services/tempoRealService.ts`) é bem feito: reconexão com *backoff* exponencial, token no subprotocolo, *keep-alive* e callback de recarga. O hook `useTempoReal` o encapsula. O problema é a **cardinalidade**: cada consumidor cria seu próprio cliente.

| Consumidor | Mecanismo |
| :--- | :--- |
| `components/layout/EscutaFilaTempoReal.tsx:31` | WebSocket próprio |
| `pages/PainelTaticoPage.tsx:182` | WebSocket próprio |
| `pages/InicioPage.tsx:113` | WebSocket próprio |
| `components/layout/NotificationBell.tsx:99` | *polling* a cada 15 s |
| `components/layout/Sidebar.tsx:221` | *polling* a cada 30 s |

Um delegado com o painel aberto mantém até três conexões e dois *pollings*, e cada conexão reconecta e recarrega sozinha. **Recomendação:** `<TempoRealProvider>` com uma conexão e assinatura por tipo de evento; sino e contador da barra lateral passam a reagir a `NOTIFICACAO_EMITIDA` (plano, Onda 4, 🔴).

### P28 · Service Layer + Interceptor — ✅ · ⚪

Um serviço por recurso (`services/*Service.ts`) sobre uma instância `axios` com interceptores de requisição (token, `Accept-Language`) e resposta (401 → evento `sgopi:sessao-expirada`). Ressalva menor: `api.ts` também contém os payloads e funções do portal público, que deveriam estar num `publicoService.ts`.

### P29 · RBAC no frontend — 🟡 · Criticidade 🟠 · Redundância R3

O hook `useAuth().tem(...papeis)` existe, mas as listas de papéis por tela estão escritas **duas vezes** no frontend e não derivam do mapa `Permissao` do backend:

- `App.tsx:59-70` — 12 rotas com `<RequireRole papeis={[...]}>`;
- `components/layout/Sidebar.tsx:230-241` — os mesmos 11 itens de menu com `tem(...)`;
- além de `BuscaGlobal.tsx:37`, `FilaDelegadoPage.tsx:203`, `InicioPage.tsx:33-40` e `ApreensoesAba.tsx:112-114`.

Três fontes (backend, rotas, menu) para a mesma regra. Quando divergem, o usuário vê um item de menu que leva a uma tela 403, ou não vê uma tela a que tem direito. O backend continua bloqueando, por isso 🟠 e não 🔴. **Recomendação:** um `PERMISSOES_TELA: Record<Rota, Papel[]>` único consumido por `App.tsx` e `Sidebar.tsx`; idealmente gerado do backend (endpoint `/v1/me` com as permissões do ator).

### P30 · Container/Presentational + Custom Hooks — 🟡 · Criticidade 🟠 · Redundância R2

O padrão aparece nos componentes de `components/ocorrencias/` (formulários e abas recebem dados por props) e em hooks como `useFiltrosOcorrenciasUrl`. As páginas maiores, porém, acumulam busca, estado, regras e marcação:

| Página | Linhas | `useState` |
| :--- | ---: | ---: |
| `InqueritosPage.tsx` | 1362 | 30 |
| `MedidasProtetivasPage.tsx` | 998 | 30 |
| `TrilhaAuditoriaPage.tsx` | 875 | — |
| `ComunicacaoInteragenciasPage.tsx` | 816 | 21 |
| `PainelTaticoPage.tsx` | 780 | 26 |

O padrão "lista paginada + filtro + detalhe + modal de ação" se repete nessas páginas, cada uma com seu código. **Recomendação:** hooks `usePaginacao`, `useRecurso` e subcomponentes por aba (plano, Onda 4, uma página por PR).

### P31 · Componente composto — 🟡 · Criticidade 🟢 · Redundância R3

- **Modal:** `ConfirmDialog` existe, mas 9 outros arquivos (`LaudosPage`, `InqueritosPage`, `MedidasProtetivasPage`, `TrilhaAuditoriaPage`, `ComunicacaoInteragenciasPage`, `PainelTaticoPage`, `OcorrenciaDetalhe`, `ComprovanteOcorrencia`, `AutoApreensaoView`) montam o próprio *backdrop* e diálogo; só 5 têm `role="dialog"`, o que afeta acessibilidade (foco e `Esc`).
- **Select:** dois componentes com o mesmo papel — `GlideSelect` (13 usos) e `SelectField` (2 usos).

**Recomendação.** `<Modal>` único com foco preso, `Esc` e `aria-modal`; manter só `GlideSelect` e migrar os 2 usos de `SelectField` (plano, Onda 4, 🟢).

---

## 10. Testes

### P32 · Test Double compartilhado — 🟡 · Criticidade 🟢 · Redundância R2

`tests/fakes/` já tem fakes compartilhadas (`RelogioFake`, `UnidadeDeTrabalhoFake`, `AuditoriaFake`, `PublicadorEventosFake`, `GeradorNumeroSequencialFake` e repositórios), mas **23 classes fake** continuam declaradas dentro de arquivos de teste, várias duplicando as compartilhadas:

| Fake local | Cópias | Já existe em `tests/fakes/`? |
| :--- | :-: | :--- |
| `RepoNotifFake` | 3 | Sim (`repositorio_notificacao_fake.py`) |
| `AuditoriaFake` / `AuditFake` | 3 | Sim (`portas_fake.py`) |
| `PublicadorFake` / `PubFake` | 3 | Sim (`portas_fake.py`) |
| `RepoOcorrenciaFake` / `RepoOcFake` / `FakeRepoOcorrencia` | 4 | Sim (`repositorio_ocorrencia_fake.py`) |
| `ArmazenamentoFake` | 2 | Sim (`repositorio_laudo_inquerito_fake.py`) |
| `EmailFake` | 2 | Não |
| `RepositorioInqueritoFake` | 1 local + 1 compartilhada | Sim |

Concentram-se em `test_emitir_alerta_vencimento.py`, `test_calcular_areas_risco.py` e `test_gerir_comunicacoes_interagencias.py`. O risco é a fake local divergir do contrato da porta (uma fake que nunca lança `ConflitoError` esconde um caminho de erro). **Recomendação:** trocar pelas compartilhadas; mover `EmailFake` para `tests/fakes/` (plano, Onda 5).

---

## 11. Mapa de redundância

Consolida os pontos R2 e R3, do maior para o menor número de cópias.

| Nível | Código ou regra repetida | Cópias | Onde | Padrão que resolve |
| :-: | :--- | :-: | :--- | :--- |
| R3 | Bloco UoW + `RegistroAuditoria` + commit + publicar | 22 arquivos / 27 construções | `application/use_cases/**` | P08 Template Method |
| R3 | Funções `get_*` de uma linha e tuplas `*deps` | ~90 fábricas, 13 `*deps` | `di.py` | P02 Providers + Parameter Object |
| R3 | Cópia campo a campo entidade ↔ modelo | 7 repositórios sem mapper | `persistence/*_repositorio_sqlalchemy.py` | P07 Data Mapper |
| R3 | `_verificar_versao` | 5 | repositórios versionados | P06 repositório base |
| R3 | Listas de papéis por tela | backend + `App.tsx` + `Sidebar.tsx` + 4 componentes | frontend | P29 fonte única |
| R3 | Schema/interface de página | 5 backend + 4 frontend | routers, `services/*.ts` | P10 `Pagina[T]` |
| R3 | Modal/backdrop | 10 | páginas e componentes | P31 `<Modal>` |
| R3 | Fakes locais | 23 | `tests/unit/**` | P32 |
| R2 | Ciclo de vida de tarefa periódica | 3 | `adapters/inbound/simulador/` | P25 |
| R2 | Conexões de tempo real + *polling* | 3 WS + 2 *polling* | frontend | P27 Provider |
| R2 | Regra de posse da ocorrência | 3 backend + 1 frontend | casos de uso de ocorrência | P13 Specification |
| R2 | Tipos de evento como string | fábricas + 2 tabelas | domínio + `audiencia.py` | P18 `TipoEvento` |
| R2 | Schemas importados entre routers | 7 imports | `http/v1/` | P01 `http/schemas/` |
| R1 | Resolução do destino da viatura | 2 | `di.py` + `resolvedor_destino.py` | P16 (usar só a Strategy) |
| R1 | Padrão de configuração do simulador | 2 (divergentes) | construtor + `settings.py` | P17 |
| R1 | `GlideSelect` × `SelectField` | 2 | `components/common` | P31 |

---

## 12. Priorização

Ordem sugerida combinando criticidade, redundância e dependências entre itens. Os níveis de impacto (🔴/🟠/🟢 na última coluna) seguem o §1.1 do plano e definem a rede de proteção exigida.

| Ordem | Item | Criticidade | Redundância | Impacto da mudança | Justificativa |
| :-: | :--- | :-: | :-: | :-: | :--- |
| 1 | P06 + P07 — repositório versionado com mappers, um agregado por PR | 🔴 | R3 | 🔴 | Protege a concorrência otimista; a bateria de contrato precisa vir antes |
| 2 | P02 + P03 — `di.py` em providers, `ContextoRevisao` tipado, singletons no `lifespan` | 🔴 | R3 | 🔴 | Destrava todos os itens de aplicação; elimina a tupla posicional |
| 3 | P18 + P20 — `TipoEvento` e teste de cobertura da audiência | 🔴 | R2 | 🟠 | Barato; elimina perda silenciosa de evento por string errada |
| 4 | P27 — `<TempoRealProvider>` | 🔴 | R2 | 🔴 | RF02 do MVP; depende de 3 para assinar por tipo |
| 5 | P08 — migrar 6 comandos ao `ComandoAuditado` e criar `ComandoCriacaoAuditado` | 🟠 | R3 | 🔴 | Maior redundância da aplicação; a ordem commit → publicar fica garantida |
| 6 | P29 — fonte única de permissões de tela | 🟠 | R3 | 🟠 | Elimina divergência entre rotas, menu e backend |
| 7 | P13 — especificação de posse da ocorrência | 🟠 | R2 | 🟢 | Local ao pacote de ocorrência |
| 8 | P01 — schemas fora dos routers e contratos novos no `import-linter` | 🟠 | R2 | 🟠 | Fecha a lacuna que o build não detecta |
| 9 | P17 + P25 — simulador só com valores do settings; base `TarefaPeriodica` | 🟠 / 🟢 | R1 / R2 | 🟠 | Corrige a divergência 300 m × 35 m nos testes |
| 10 | P30 — quebrar páginas gigantes | 🟠 | R2 | 🟠 | Uma página por PR |
| 11 | P10, P14, P15, P21, P31, P32 | 🟢 | — | 🟢 | Itens mecânicos, bons como aquecimento |

**Itens novos para incluir no `PLANO_REFATORACAO_2026-11.md`:** extensão do `ComandoAuditado` com variante de criação (P08), especificação de posse da ocorrência (P13), máquina de estados do laudo (P14), `TipoEvento` como Enum (P18) e base `TarefaPeriodica` (P25).
