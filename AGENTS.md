# 🤖 Diretrizes para Agentes de IA e Desenvolvedores — SGOPI Sentinela

Este arquivo estabelece as regras canônicas de engenharia para qualquer **agente de IA** (Antigravity, Cursor, GitHub Copilot, Claude Code, etc.) ou **desenvolvedor** trabalhando no repositório **SGOPI Sentinela**.

---

## 1. 📖 Fonte Única da Verdade

1. **Documentação Oficial:** Toda implementação deve seguir estritamente o arquivo [`docs/DOCUMENTACAO_DE_ENGENHARIA.md`](docs/DOCUMENTACAO_DE_ENGENHARIA.md).
2. **Diagramas UML:** Antes de implementar ou alterar casos de uso, consulte obrigatoriamente os diagramas em [`docs/diagramas/`](docs/diagramas/) (especialmente os diagramas de sequência em `docs/diagramas/sequencia/`).
3. **Escopo Canônico do MVP:** Foco rigoroso nos requisitos **RF01** (Gestão de Ocorrência Policial), **RF04** (Validação pelo Delegado) e **RF02** (Monitoramento GPS e Despacho Tático). Não invente requisitos fora do escopo.
   * **Extras já implementados (fora do escopo canônico do MVP):** RF03 (Inventário de Apreensões), RF05 (Manchas Criminais / *heatmap* e banner de criticidade), RF06 (Inquéritos), RF07 (Laudos Periciais), RF08 (Autenticação Pública de Documentos — `/autenticar`), RF09 (Medidas Protetivas), RF10 (Comunicação Interagências com ofícios rastreáveis), notificações in-app, indicadores/áreas de risco dinâmicas, DEC-03 (Pin Vetorial SVG), arquivamento/exclusão lógica de ocorrência, gerador de ocorrências de demonstração e orquestrador de despacho automático (com viatura de apoio). Esses itens são **extras** e não redefinem o MVP.
   * **No app mobile**, a equipe aprovou levar RF06 (Inquéritos) e RF09 (Medidas Protetivas) à aba "Cartório", com as mesmas regras e papéis do backend; continuam sendo extras.
   * Novos trabalhos **não** devem ampliar o escopo além de RF01/RF04/RF02 (nem expandir os extras acima) sem aprovação explícita da equipe.

---

## 2. 🛠️ Stack Tecnológica Oficial (Proibido Alucinar Outras)

* **Backend:**
  * **Linguagem:** Python ≥ 3.13.
  * **Framework Web:** FastAPI (rotas REST e WebSockets nativos).
  * **Gerenciador:** `uv` (não utilize `pip` direto ou `poetry`).
  * **Banco de Dados:** PostgreSQL 16 (com suporte a SQLite em memória nos testes automatizados).
  * **ORM & Migrações:** SQLAlchemy 2.0 (async) e Alembic.
* **Frontend:**
  * **Linguagem & Framework:** React 18, TypeScript, Vite.
  * **Mapas:** Leaflet com tiles do OpenStreetMap.
  * **Comunicação em Tempo Real:** WebSockets nativos do FastAPI (JSON bidirecional).
* **Mobile (`mobile/`):**
  * **Linguagem & Framework:** Dart ≥ 3.14 e Flutter (stable ≥ 3.50), alvo Android.
  * **UI:** `material_ui` (o `package:flutter/material.dart` está depreciado).
  * **Estado & DI:** Riverpod 3 (`riverpod` puro em `application/`, `flutter_riverpod` na apresentação).
  * **Navegação:** `go_router`. **HTTP:** Dio. **Tempo real:** `web_socket_channel`. **Mapa:** `flutter_map` com tiles do OpenStreetMap. **Sessão:** `flutter_secure_storage`. **GPS/câmera:** `geolocator` e `image_picker`.
  * Cliente da mesma API REST `/v1`: **não** compartilha código com `backend/` nem `frontend/`, só o contrato HTTP.

---

## 3. 🏛️ Arquitetura Hexagonal (*Ports & Adapters*) — Regras Inegociáveis

A estrutura do backend em `backend/src/` segue divisão estrita validada por **`import-linter`**:

```text
backend/src/
├── domain/              # 1. CORE PURO: Regras de negócio invariantes
├── application/
│   ├── use_cases/       # 2. CASOS DE USO: Orquestração do fluxo
│   └── ports/           # 3. CONTRATOS: Interfaces abstratas
│       ├── inbound/     #    Portas de entrada (Interface* + DTOs)
│       └── outbound/    #    Portas de saída (Repositorio*, PortaAuditoria, Relogio...)
├── adapters/            # 4. TECNOLOGIA: HTTP, WebSockets, Repositórios SQLAlchemy
└── infrastructure/      # 5. CONFIGURAÇÃO: DI, engine de banco e logs
```

### 🚫 Proibições Estritas (A quebra falhará o build):
1. **`domain/` é Python Puro:**
   * **NUNCA** importe FastAPI, Starlette, SQLAlchemy, Pydantic, Alembic, Jose, Argon2 ou qualquer lib externa no `domain/`.
   * Entidades de domínio são **`dataclasses` padrão do Python** ou classes puras, nunca modelos de ORM nem schemas HTTP.
2. **`application/use_cases/` só enxerga `domain/` e `application/ports/`:**
   * **NUNCA** acesse banco de dados diretamente dentro de um caso de uso.
   * **NUNCA** instancie adaptadores concretos (ex: `OcorrenciaRepositorioSQLAlchemy()`) no caso de uso. Toda dependência deve ser injetada via interface da porta (`application/ports/outbound/`).
3. **`application/ports/` define abstrações puras:**
   * Portas de entrada e saída devem herdar de `abc.ABC` com métodos `@abstractmethod`.
   * Use DTOs (dataclasses puras) para transporte entre camadas.
4. **`adapters/` implementa portas:**
   * `adapters/inbound/http/`: Usa FastAPI e Pydantic para validação na borda, traduz requisições para DTOs e chama casos de uso.
   * `adapters/outbound/persistence/`: Implementa as portas de repositório usando SQLAlchemy e converte entre modelos relacionais e entidades de domínio.
5. **Composition Root:**
   * O único arquivo autorizado a instanciar adaptadores e injetá-los nos casos de uso é o [`backend/src/infrastructure/di.py`](backend/src/infrastructure/di.py).

### 📱 App mobile (`mobile/lib/`) — mesmas ideias, validadas por `mobile/test/arquitetura_test.dart`

```text
mobile/lib/
├── core/            # dominio/ (Falha, EnumApi, Pagina, Relogio), aplicacao/, http/ (Dio), apresentacao/ (design/, componentes/), l10n/
├── features/<f>/    # autenticacao, ocorrencias (RF01), revisao (RF04), notificacoes, preferencias (tema e idioma), tempo_real (WebSocket), painel (RF02 da Central), inqueritos e medidas (RF06/RF09, extras) e cartorio (aba que os junta)
│   ├── domain/      #   Dart puro: entidades, regras espelhadas do backend e portas (abstract interface class)
│   ├── application/ #   casos de uso (`executar`) e Notifiers; só enxergam domain/, Dart puro e `package:riverpod`
│   ├── data/        #   adaptadores: repositórios Dio, mappers JSON, GPS, câmera, armazenamento seguro
│   └── presentation/#   telas e widgets; nunca importam data/ nem Dio
└── app/             # di.dart (COMPOSITION ROOT), tema, roteador, barra de abas e guarda de rotas por papel
```

* **`domain/` é Dart puro:** proibido `package:flutter`, `material_ui`, Dio, Riverpod, plugins e `dart:io`/`dart:ui`.
* **Composition Root:** só [`mobile/lib/app/di.dart`](mobile/lib/app/di.dart) instancia adaptadores de `data/` e os liga às portas (providers que lançam `PortaNaoConfigurada` até serem substituídos).
* **Design system:** cores só por `Theme.of(context).colorScheme` ou `context.cores` (`CoresSgopi`), com os tokens do web em `core/apresentacao/design/paleta.dart`; nada de `Color(0x...)` nas telas. Componentes comuns (`CartaoSecao`, `EstadoVazio`, `BarraAcoes`...) ficam em `core/apresentacao/componentes/`.
* **Toda string visível** entra em `app_pt.arb` **e** `app_en.arb` (o teste `traducoes_test.dart` falha se faltar uma).
* **O backend é a autoridade:** regras espelhadas no app (tamanhos mínimos, limites, papéis) só evitam ida e volta à rede; mantenha os nomes e o arquivo de origem no comentário.

---

## 4. 💎 Princípios SOLID & Clean Code Obrigatórios

* **S — Single Responsibility Principle (SRP):**
  * Cada caso de uso deve ter **uma única responsabilidade** e expor um método principal `executar(...)`.
  * Métodos e funções devem ser curtos (< 35 linhas) e com objetivo claro.
* **O — Open/Closed Principle (OCP):**
  * Novas regras e comportamentos devem ser adicionados através de novas implementações de portas ou novos casos de uso, sem modificar código estável.
* **L — Liskov Substitution Principle (LSP):**
  * Adaptadores substitutos (ex: repositório em memória para testes e repositório PostgreSQL para produção) devem honrar 100% dos contratos das portas sem lançar exceções inesperadas.
* **I — Interface Segregation Principle (ISP):**
  * Portas devem ser coesas e específicas (`PortaAuditoria`, `RepositorioViatura`, `RepositorioOcorrencia`), evitando interfaces "gordas" com métodos desnecessários.
* **D — Dependency Inversion Principle (DIP):**
  * Módulos de alto nível (`application`) nunca dependem de módulos de baixo nível (`adapters`). Ambos dependem de abstrações (`ports`).
* **Clean Code, Tipagem Estrita e Documentação:**
  * **Tipagem Estrita (PEP 484):** Obrigatória em **todos os parâmetros e retornos** (incluindo `-> None`, `dict[str, Any]`, `list[T]`, `UUID | None`) em **código novo ou refatorado**. Não omita anotações de tipo.
  * **Docstrings Úteis (PEP 257) & Sem Óbvio:** Classes, interfaces/portas e métodos públicos devem documentar contexto de negócio, invariantes ou detalhes técnicos relevantes. **Não comente código óbvio:** evite docstrings vazias ou puramente redundantes que apenas repetem o nome ou assinatura do método.
  * Nomenclatura expressiva e semântica (em português para o domínio policial, seguindo o padrão já estabelecido: `numero_protocolo`, `viatura_id`, `relato`, etc.).
  * Não use números mágicos nem strings literais espalhadas (use Enums e constantes de domínio). Regra fixa do negócio vira constante de módulo junto da entidade; parâmetros de uma heurística ajustados em conjunto (pesos, raios, janelas) vão para uma `@dataclass(frozen=True) Parametros...` no domínio; configuração que varia por ambiente fica no `settings.py` (ver `docs/implementacao/PLANO_REFATORACAO_2026-11.md`).
* **Blocos de domínio reutilizáveis (use antes de escrever código novo):**
  * **Controle de acesso:** `domain/usuario/permissoes.py` — `ator.exigir(Permissao.X, mensagem, chave)` no caso de uso e `exigir_permissao(Permissao.X)` no router. Não declare tuplas de papéis nem `if ator.papel != ...`.
  * **Auditoria:** eventos de auditoria tipados — classe base `domain/auditoria/evento.py` (`EventoAuditoria`) e uma subclasse por ação no `auditoria.py` de cada agregado (ex.: `OcorrenciaValidada`). O caso de uso grava `await auditoria.registrar(Evento.de(...), ator.contexto_auditoria(agora))` dentro da UoW. Ação nova = nova subclasse com `OPERACAO` (`dominio.acao`) e `ENTIDADE`; ela entra sozinha no catálogo (`GET /v1/auditoria/catalogo`). Não monte `RegistroAuditoria` à mão. Diagramas em `docs/diagramas/auditoria-eventos.md`.
  * **Estados:** `domain/shared/maquina_estados.py` — transições declaradas numa tabela `(estado, operação) -> estado` por agregado.
  * **Versão otimista:** mixin `domain/shared/versionado.py` — toda mutação chama `self._tocar(instante)`.
  * **Validação:** `domain/shared/validacao.exigir_texto` e `domain/shared/enums.interpretar_enum` para textos obrigatórios e conversão de enums vindos da borda.

---

## 5. 🛡️ Imutabilidade e Auditoria (RNF03)

* **Sem Deleções Físicas:** Nunca execute `DELETE` em tabelas de negócio (`ocorrencias`, `viaturas`, `evidencias`, entre outras). A retirada de registros é sempre lógica:
  * **Ocorrência:** transições de status `ARQUIVADA` ou `EXCLUIDA` (atos privativos do Delegado, com motivo obrigatório em `motivo_arquivamento`/`motivo_exclusao` e autoria em `arquivada_por_id`/`excluida_por_id`);
  * **Viatura:** indisponibilidade temporária usa `INDISPONIVEL`; exclusão de cadastro autorizada usa `ativo = false` e situação `INDISPONIVEL`, sem ordem ativa nem atendimento. A linha e seus vínculos são preservados;
  * **Evidências:** são vínculos permanentes da ocorrência (sem exclusão);
  * Tabelas que possuem a coluna `ativo` (ex.: `usuarios`, `envolvidos`, `inqueritos`, `laudos_periciais`, `medidas_protetivas`) usam `ativo = false`.
* **Tabelas Append-Only:** As tabelas `registros_auditoria` e `historico_status_ocorrencia` são estritamente incrementais. Jamais execute `UPDATE` ou `DELETE` nelas.
* **Integridade Criptográfica:** Toda ocorrência validada deve computar e registrar seu `hash_narrativa` (SHA-256) imutável.

---

## 6. 🧪 Verificação Obrigatória Antes de Concluir Tarefas

Todo agente ou desenvolvedor deve rodar e garantir que os comandos abaixo passam **sem nenhum erro**:

```bash
# 1. Contratos da Arquitetura Hexagonal (Zero violações permitidas)
cd backend && PYTHONPATH=src uv run lint-imports --config pyproject.toml

# 2. Suíte de Testes com Cobertura >= 80% em domain/ e application/
uv run pytest --cov

# 3. Tipagem e Build do Frontend
cd ../frontend && npx tsc --noEmit && npm run build

# 4. App mobile: formatação, análise, testes e contratos da arquitetura
cd ../mobile && dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test
```

Atalho que repete o CI inteiro localmente (inclui ruff, migrações, testes E2E, piso de cobertura por arquivo, Vitest e `npm audit`):

```bash
./scripts/verificar.sh            # completo
./scripts/verificar.sh --rapido   # arquitetura, ruff, testes sem E2E, tsc e Flutter
```

Ative uma vez por clone o pre-commit versionado (`./scripts/instalar-hooks.sh`): ele roda ruff e import-linter quando o commit tem Python do backend, `tsc` quando tem TypeScript do frontend e `dart format` + `flutter analyze` quando tem Dart do mobile. Não o contorne com `--no-verify`.

---

## 7. 🧰 Skills de Agentes

Roteiros reutilizáveis em `.claude/skills/<nome>/SKILL.md`. O Claude Code os carrega automaticamente (este arquivo é importado pelo `CLAUDE.md`); agentes de outras ferramentas devem ler o `SKILL.md` correspondente antes da tarefa:

| Skill | Quando usar |
| :--- | :--- |
| [`backend-tdd`](.claude/skills/backend-tdd/SKILL.md) | Implementar, alterar ou refatorar o backend com TDD (testes por camada, fakes, padrões do projeto) |
| [`frontend-tdd`](.claude/skills/frontend-tdd/SKILL.md) | Implementar, alterar ou refatorar o frontend com TDD (Vitest para lógica, Cypress para fluxos) |
| [`mobile-tdd`](.claude/skills/mobile-tdd/SKILL.md) | Implementar, alterar ou refatorar o app mobile com TDD (testes por camada, fakes, widget tests de fluxo) |
| [`verificar`](.claude/skills/verificar/SKILL.md) | Antes de commitar, abrir PR ou concluir uma tarefa: roda `scripts/verificar.sh` e corrige as falhas |
| [`handoff`](.claude/skills/handoff/SKILL.md) | Passar o trabalho para outra sessão de agente (documento de passagem em diretório temporário) |

A arquitetura e as regras ficam neste arquivo; as skills só trazem o roteiro de trabalho e apontam para cá.

---

## 8. 🚫 Higiene de Saída de IA

* **NUNCA** inclua artefatos de chat de LLM (`contentReference`, notas de prompt, etc.) em arquivos de código ou documentação.
* Commits devem seguir rigorosamente o padrão **Conventional Commits** (`feat(escopo): ...`, `fix(escopo): ...`, `docs(escopo): ...`).
