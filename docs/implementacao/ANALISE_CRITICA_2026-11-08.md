# Análise Crítica do Repositório — SGOPI Sentinela (08/11/2026)

**Natureza do documento:** varredura estática, somente leitura. Nenhum código, teste, configuração ou lógica foi alterado. Este arquivo é o único artefato produzido.

**Base analisada:** branch `matheus-Fastapi`, commit `ad196de`, árvore limpa.

Caminhos do backend são relativos a `backend/src/`; os do frontend, a `frontend/src/`.

---

## Sumário

1. [Método e estado verificado](#1-método-e-estado-verificado)
2. [Resumo executivo](#2-resumo-executivo)
3. [Erros e falhas de comportamento](#3-erros-e-falhas-de-comportamento)
4. [Segurança e LGPD](#4-segurança-e-lgpd)
5. [Inconsistências](#5-inconsistências)
6. [Acoplamento e arquitetura](#6-acoplamento-e-arquitetura)
7. [Redundância e padrões de projeto recomendados](#7-redundância-e-padrões-de-projeto-recomendados)
8. [Qualidade de código (Clean Code / tipagem)](#8-qualidade-de-código-clean-code--tipagem)
9. [Frontend](#9-frontend)
10. [Testes](#10-testes)
11. [Build, dependências e higiene do repositório](#11-build-dependências-e-higiene-do-repositório)
12. [Relação com o `PLANO_REFATORACAO_2026-11.md`](#12-relação-com-o-plano_refatoracao_2026-11md)
13. [Priorização sugerida](#13-priorização-sugerida)
14. [O que ficou de fora (fora do escopo deste prompt)](#14-o-que-ficou-de-fora-fora-do-escopo-deste-prompt)

---

## 1. Método e estado verificado

### 1.1 Como a varredura foi feita

- Leitura do `AGENTS.md`, `pyproject.toml`, CI (`.github/workflows`), `docker-compose.yml`, `.gitignore`, `.env.example`, `README.md`, regras de agentes (`.cursorrules`, `.github/copilot-instructions.md`) e do `PLANO_REFATORACAO_2026-11.md`.
- Leitura integral dos pontos de maior acoplamento e risco: `infrastructure/di.py`, `main.py`, `infrastructure/config/settings.py`, `adapters/inbound/http/deps.py`, `middleware.py`, `exportacao_csv.py`, WebSocket (`tempo_real_router.py`, `audiencia.py`, `gerenciador_conexoes.py`), publicador de eventos, UoW, repositório de ocorrências, segurança (JWT, limitador, armazenamento em disco), casos de uso de revisão, despacho, notificações, inteligência/áreas de risco, alerta de vencimento de medidas, interagências, autenticação e laudos.
- Varreduras por padrão (grep) em todo `backend/src` e `frontend/src`: `except Exception`, `type: ignore`, `datetime.now`, strings mágicas, checagens de papel, `uow | None`, chaves de i18n, `style={{`, `any`, `setInterval`, listas de papéis no frontend.
- Script de conferência das chaves `chave="..."` do backend contra `infrastructure/i18n/locales/*/default.json`.
- Comparação da matriz de permissões do backend (`domain/usuario/permissoes.py`) com as rotas e o menu do frontend.

### 1.2 Verificação executada (somente leitura)

| Verificação | Resultado |
| :--- | :--- |
| `lint-imports` | 4 contratos mantidos, 0 violações |
| `ruff check src tests` | Sem apontamentos |
| `pytest --cov` (sem E2E) | 930 passaram, 13 pulados (E2E sem servidor), cobertura 96,73% |
| `npx tsc --noEmit` | Sem erros |
| `vitest run` | 5 arquivos, 16 testes, todos passando |

Os comandos automáticos estão verdes. **Quase todos os achados abaixo passam pelo CI atual**: são falhas de regra de negócio, segurança, consistência e design que nenhum dos contratos e linters existentes detecta.

> Observação de ambiente: localmente o `uv run` executou **Python 3.14.5**, enquanto o CI usa 3.13. Não há `.python-version` versionado (ver §11).

---

## 2. Resumo executivo

| Severidade | Qtde | Destaques |
| :--- | :---: | :--- |
| **Alta** | 8 | Ciência de alerta sem checagem de destinatário (IDOR); `X-Forwarded-For` lido pelo lado errado (burla de limites/auditoria); manchas criminais contam ocorrências excluídas/rejeitadas e filtram data depois do `LIMIT`; alerta de vencimento publica evento antes do commit e não verifica permissão; e-mail SMTP síncrono dentro da requisição; divergência de permissões frontend × backend; laudo sobrescreve `perito_id` e grava arquivo antes de validar |
| **Média** | 17 | Arquivo órfão em disco; memória ilimitada no limitador; enumeração de login por tempo; WebSocket mantém usuário desativado; `departamento_origem` livre; `Responder` sem evento; 36 chaves de i18n ausentes; regra de papéis fora do catálogo em 7 casos de uso e 12 rotas; UC12 "automático" sem rotina |
| **Baixa / dívida** | 25+ | Tipagem incompleta, strings mágicas, duplicações no `di.py`, ESLint ausente, 707 estilos inline, scripts duplicados, documentação divergente |

---

## 3. Erros e falhas de comportamento

### E-01 · Manchas criminais contam ocorrências excluídas, rejeitadas e arquivadas — **Alta**
`application/use_cases/inteligencia/calcular_areas_risco.py:46`

```python
todas = await self._repo_ocorrencia.listar(FiltroOcorrencias(limit=500, mais_recentes_primeiro=True))
```

- `FiltroOcorrencias.status` vazio **não** aplica `ESTADOS_VISIVEIS_POR_PADRAO` (essa regra só existe em `ListarOcorrencias._status`). Resultado: ocorrências `EXCLUIDA` (exclusão lógica — RNF03), `REJEITADA` e `ARQUIVADA` entram no cálculo de hotspots, no alerta tático e no motor de conexões (que consome este caso de uso).
- A janela de `dias` é aplicada **em Python, depois do `LIMIT 500`**. É exatamente a classe de bug corrigida na Onda 0 para ofícios ("filtro de departamento rodava em Python depois do LIMIT"). Com volume real, ocorrências dentro da janela são silenciosamente descartadas.
- A janela usa `criada_em` (registro) e não `data_hora_fato` (o repositório já oferece `data_fato_de`/`data_fato_ate`).
- O agrupamento é guloso e depende da ordem de iteração: o mesmo conjunto de pontos gera manchas diferentes conforme a ordenação.

### E-02 · Alerta de vencimento de medida: evento antes do commit, transação incompleta — **Alta**
`application/use_cases/medida_protetiva/emitir_alerta_vencimento.py:160-235`

Ordem atual em `_processar_alerta_medida`:
1. envia e-mail (efeito externo irreversível);
2. `self._repo_notif.salvar(notif)` — **fora** de qualquer `async with self._uow`;
3. publica `MEDIDA_VENCIMENTO_ALERTA` no WebSocket — **antes** do commit;
4. registra auditoria — fora do bloco da UoW;
5. só então abre `async with self._uow` para salvar a medida e fazer commit.

Consequências:
- Se o `salvar(medida)` falhar (ex.: conflito de versão otimista), os painéis já receberam o evento e o e-mail já saiu, mas notificação, auditoria e carimbo são desfeitos — a trilha de auditoria (RNF03) fica sem o registro de um e-mail oficial efetivamente enviado.
- Exceção nos passos 2–4 não passa pelo `__aexit__` da UoW (não há rollback explícito).
- O caso de uso **não chama `ator.exigir(...)`** (defesa em profundidade ausente; os demais casos de uso de medida chamam).
- O modo manual (`medida_id` informado) **não verifica `precisa_alerta` nem o status**: permite alertar medida `REVOGADA`/`EXPIRADA` e alertar a mesma medida repetidas vezes, contrariando a regra de negócio da documentação ("emitido exatamente uma vez", `DOCUMENTACAO_DE_ENGENHARIA.md:935`).
- `EntidadeNaoEncontradaError` sem `chave` (linha 71) → mensagem não traduzível.
- A varredura em lote lê no máximo 500 medidas (`limit=500`, linha 91) sem paginação: a partir da 501ª, medidas vigentes nunca recebem alerta, sem aviso.

### E-03 · Envio SMTP síncrono dentro da requisição HTTP — **Alta (disponibilidade)**
`POST /v1/medidas/verificar-vencimentos` → `EmitirAlertaVencimentoMedidaUseCase` → `EnviadorEmailSMTP` (timeout de 10 s por envio, `adapters/outbound/email/enviador_email_smtp.py:90`).

Em lote, até 500 medidas × até 10 s cada podem manter a requisição aberta por minutos, segurando uma conexão do pool e a transação. Não há fila, *outbox* nem tarefa em segundo plano.

### E-04 · UC12 documentado como rotina automática, implementado só como botão — **Média**
`DOCUMENTACAO_DE_ENGENHARIA.md:917` descreve "processo automatizado executado em rotina de background que monitora diariamente". No código não existe agendador: o "modo automático" (`"modo": "automatico_lote"`) só roda quando um usuário chama o endpoint. O retorno rotula como automático algo disparado manualmente.

### E-05 · Laudo: `perito_id` sobrescrito e arquivo gravado antes da validação — **Alta**
`application/use_cases/laudo/anexar_laudo.py:64` e `domain/laudo/entity.py:118-144`

- `anexar_laudo_concluido` faz `self.perito_id = perito_id` com o id de **quem anexa**. Como `ANEXAR_LAUDO` inclui o Delegado, um laudo anexado pelo Delegado passa a registrá-lo como perito. Também não há verificação de que o perito que anexa é o designado (a mensagem de erro fala em "Perito Criminal responsável", mas a regra não existe).
- O arquivo é salvo no disco (linha 64) **antes** de a entidade validar status (`laudo.ja_concluido`) e tamanho das conclusões. Toda tentativa rejeitada deixa um arquivo órfão em `storage/`.
- A validação de formato olha só a extensão `.pdf`; a evidência (`anexar_evidencia.py:35`) confere os *magic bytes* `%PDF-`. Duas regras diferentes para o mesmo tipo de arquivo; o laudo é servido depois como `application/pdf` `inline`.
- O status do laudo é verificado com `if self.status not in (...)`, sem a `MaquinaEstados` usada por Ocorrência, Viatura, Inquérito e Medida.

### E-06 · Arquivo órfão também em evidências — **Média**
`application/use_cases/ocorrencia/anexar_evidencia.py:92` grava no armazenamento e só depois faz `commit` (linha 120). Falha de commit (conflito de versão, limite de evidências) deixa o arquivo no disco. Não há compensação nem rotina de limpeza.

### E-07 · `ConfirmarCienciaAlerta` marca qualquer notificação como lida para todos — **Alta** (ver também S-01)
`application/use_cases/inteligencia/calcular_areas_risco.py:211-262`

- Não verifica se a notificação é do tipo `ALERTA_CRITICIDADE`.
- Chama `notif.marcar_lida(agora)` + `salvar(notif)` (estado global), enquanto `MarcarNotificacaoLidaUseCase` registra leitura **por usuário** (`registrar_leitura`). Dois modelos de "lida" convivem; a ciência de um supervisor apaga o "não lida" de todos os destinatários do papel.
- `alerta_id: str` é convertido dentro do caso de uso; ID malformado vira 404 com mensagem sem `chave`.

### E-08 · `ResponderComunicacaoInteragencias` não publica evento — **Média**
`application/use_cases/interagencias/gerir_comunicacoes.py:195-286`

Recebe `publicador_eventos` (linha 212) e nunca o usa: a notificação de resposta é gravada, mas não chega em tempo real (o envio original publica `COMUNICACAO_INTERAGENCIAS_CRIADA` e `notificacao_emitida`). O destinatário só vê a resposta pelo *polling* de 15 s do sino.

### E-09 · Tipos de alerta de criticidade aceitam carga livre — **Média**
`calcular_areas_risco.py:143-158`: `executar(ator, dados_alerta: dict)` grava o `dict` inteiro em `metadados` e lê `papel_destinatario` como texto. O schema Pydantic do router valida hoje, mas o contrato da porta aceita qualquer `dict`, e o caso de uso **não chama `ator.exigir(Permissao.EMITIR_ALERTA_TATICO)`**.

### E-10 · Máquina de estados de Ocorrência incompleta — **Baixa**
`domain/ocorrencia/status.py`: `ARQUIVAR` e `EXCLUIR` estão em `OperacaoOcorrencia`, mas não em `TRANSICOES`; são tratadas por conjuntos paralelos (`ESTADOS_ARQUIVAVEIS`, `ESTADOS_EXCLUIVEIS`). O comentário diz que `EXCLUIDA` é "terminal absoluto", mas `ESTADOS_TERMINAIS` contém só `REJEITADA` e `ENCERRADA`. Duas fontes de verdade para transições do mesmo agregado.

### E-11 · `assert` em fluxo de produção — **Baixa**
`application/use_cases/auth/autenticar_usuario.py:71` usa `assert usuario is not None`. Com `python -O` a verificação some.

---

## 4. Segurança e LGPD

### S-01 · IDOR na ciência de alerta — **Alta**
`POST /v1/inteligencia/alertas-criticidade/{alerta_id}/confirmar-ciencia` exige apenas `DAR_CIENCIA_ALERTA` (Supervisor/Delegado). O caso de uso não confere `notif.destinada_a(ator.id, ator.papel)`. Um supervisor pode, conhecendo o UUID, marcar como lida **qualquer** notificação, inclusive pessoais de outro usuário ou de ofícios sigilosos, e a ação é auditada como "ciência". `MarcarNotificacaoLidaUseCase` faz a checagem correta e responde 404; o padrão não foi reaproveitado.

### S-02 · `X-Forwarded-For` lido pela esquerda — **Alta**
`adapters/inbound/http/deps.py:43-49`

```python
return encaminhado.split(",")[0].strip()
```

Proxies reversos **acrescentam** o IP real ao fim do cabeçalho. O primeiro valor é controlado pelo cliente. Basta enviar `X-Forwarded-For: 1.2.3.4` para, a cada requisição, trocar o IP percebido e:
- burlar os limitadores de login, de registro público e de consulta pública (anti-enumeração);
- gravar IP falso na auditoria (RNF03) e no `Ator.ip`.
O correto é percorrer da direita para a esquerda descartando os proxies confiáveis.

### S-03 · Limitador em memória sem expurgo — **Média**
`adapters/outbound/seguranca/limitador_em_memoria.py`: `_tentativas` só perde a chave quando ela atinge o máximo ou é limpa por sucesso. Cada par `login|ip` ou IP que falha menos que o máximo fica para sempre no dicionário. Combinado com S-02 (IP arbitrário por requisição), é um vetor de crescimento ilimitado de memória. Também não há limite por conta (rotação de IP) nem por IP entre logins diferentes (*credential stuffing*).

### S-04 · Enumeração de login por tempo de resposta — **Média**
`autenticar_usuario.py:94-101`: com login inexistente ou inativo, `_motivo_falha` retorna antes de executar o Argon2. A resposta é idêntica no corpo, mas mensuravelmente mais rápida, o que revela quais logins existem. Mitigação usual: verificar contra um hash fictício.

### S-05 · WebSocket mantém usuário desativado conectado — **Média**
`adapters/inbound/websocket/tempo_real_router.py`: `exigir_usuario_ativo` roda só no *handshake*. A cada *keep-alive* só a expiração do token é reavaliada. Usuário desativado ou com papel trocado continua recebendo eventos (posições de viatura, ocorrências, ofícios do papel antigo) por até 8 h. No REST, a mesma situação é bloqueada a cada requisição.

### S-06 · Áreas de risco expostas a qualquer autenticado — **Média**
`adapters/inbound/http/v1/inteligencia_router.py` — `GET /areas-risco` usa só `ator_atual` (sem `Permissao`). Qualquer papel autenticado (inclusive Perito e Escrivão) recebe a lista de `protocolos` e naturezas de todas as ocorrências agrupadas, incluindo as excluídas (E-01). O caso de uso também não recebe `ator`.

### S-07 · Origem do ofício declarada pelo cliente — **Média**
`interagencias_router.py:45,59,69` — `departamento_origem: str` vem do corpo da requisição. O remetente pode se apresentar como qualquer departamento, e as notificações e a resposta herdam esse valor. O departamento deveria vir do cadastro do usuário (o plano já prevê enum, mas não a origem confiável).

### S-08 · Defesa em profundidade ausente em casos de uso — **Média**
Casos de uso **sem** `ator.exigir(...)` ou equivalente, confiando só no router:
`EmitirAlertaVencimentoMedidaUseCase`, `EmitirAlertaCriticidadeUseCase`, `ConfirmarCienciaAlertaUseCase`, `CalcularAreasRiscoUseCase` (nem recebe `ator`).
Contraria o `AGENTS.md` §4 ("`ator.exigir(...)` no caso de uso") e o padrão dos demais módulos.

### S-09 · CSP permite WebSocket para qualquer host — **Baixa**
`frontend/vite.config.ts:18`: `connect-src 'self' ws: wss:` libera conexão WebSocket para **qualquer** origem, abrindo um canal de exfiltração se houver XSS. A origem da API já é calculada (`origensApi`); `ws:`/`wss:` genéricos são desnecessários quando a API é a própria origem.

### S-10 · Outras observações de segurança — **Baixa**
- `scripts/cadastrar_*.py` aceitam o PAT do GitHub por `--token` (fica no histórico do shell e na lista de processos).
- `docker-compose.yml` publica o Postgres com senha `admin` em todas as interfaces do host (aceitável só em dev; não há aviso).
- JWT sem `iss`/`aud` e sem revogação explícita (mitigado pela checagem de usuário ativo no REST, mas não no WS — ver S-05).
- Rate limit, WebSocket e publicador de eventos são em processo: com mais de um *worker* uvicorn, os limites se multiplicam e os eventos não chegam a painéis conectados em outro processo (documentado como limitação de MVP, mas sem trava que impeça `--workers N`).

---

## 5. Inconsistências

### 5.1 Código × regras do `AGENTS.md`

| Regra | Situação encontrada |
| :--- | :--- |
| "Não declare tuplas de papéis nem `if ator.papel != ...`; use `Permissao`" | `ator.exigir_papel(Papel.X)` em 7 casos de uso (`apreensoes.py:111,135`, `registrar_ocorrencia_policial.py:31,52`, `revisar_ocorrencia.py:44,115` com `papeis: tuple[Papel, ...]`, `corrigir_ocorrencia.py:32,94`, `redefinir_prioridade.py:38`, `anexar_evidencia.py:86`); `exigir_papel(Papel.X)` em 12 rotas (`revisao_router`, `apreensoes_router`, `evidencias_router`, `ocorrencias_router`); `ator.papel == Papel.AGENTE` em `consultar_ocorrencias.py`. O plano afirma "0 checagens à mão / 0 tuplas" — a métrica só contou `if ator.papel`, não `exigir_papel`. |
| Exceções com `chave` | 4 `EntidadeNaoEncontradaError` sem `chave` (`emitir_alerta_vencimento.py:71`, `calcular_areas_risco.py:228,232`, `gerir_comunicacoes.py:111`). |
| Sem strings literais espalhadas | `papel_destinatario="DELEGADO"` (`emitir_alerta_vencimento.py:175`); `"EXCLUIDA"` literal em `inquerito_repositorio_sqlalchemy.py:134`; `prioridade: str = "MEDIA"` em ports e routers; tipos de evento como texto livre (ver 7.6). |
| Tipagem completa | Overrides sem anotação (`_aplicar`, `_evento` em `revisar_ocorrencia.py`); `-> tuple` sem parâmetros nos `_deps_*` do `di.py`; `-> dict` em casos de uso e routers do simulador; `exigir_papel`/`exigir_permissao` sem tipo de retorno; closure `_salvar_resposta` sem anotação. |
| Relógio injetado | `datetime.now(UTC)` no nome do CSV (`ocorrencias_router.py:340`, `auditoria_router.py:83`) — fora do `Relogio`. |

### 5.2 Frontend × backend — matriz de permissões

Comparação de `App.tsx:59-70` (e cópia idêntica em `components/layout/Sidebar.tsx:230-241`) com `domain/usuario/permissoes.py`:

| Rota | Frontend libera | Backend (`Permissao`) libera | Divergência |
| :--- | :--- | :--- | :--- |
| `/inqueritos` | Delegado, Supervisor | `CONSULTAR_INQUERITOS`: Delegado, Supervisor, **Operador Central** | Operador bloqueado na UI. A Onda 0 (`a93a08b`) declarou a regra unificada, mas o frontend não foi alinhado. |
| `/laudos` | Delegado, Perito, Supervisor | `CONSULTAR_LAUDOS`: + **Operador**, **Agente** | Dois papéis sem acesso pela UI. |
| `/medidas` | Delegado, Supervisor, Agente | `CONSULTAR_MEDIDAS`: + **Operador**, **Escrivão** | Dois papéis sem acesso pela UI. |
| `/interagencias` | Delegado, Supervisor, Agente, Operador, **Perito** | `ENVIAR_OFICIO`: Delegado, Supervisor, **Escrivão**, Operador | Agente e Perito veem a tela mas não podem enviar e não recebem eventos (`audiencia.py` exige `ENVIAR_OFICIO`); Escrivão, que pode enviar, não vê a tela. |

A causa é estrutural: a matriz existe em três lugares (backend, `App.tsx`, `Sidebar.tsx`). Ver 7.7.

### 5.3 Documentação × código

| Documento | Afirmação | Realidade |
| :--- | :--- | :--- |
| `README.md:46` | `seguranca/ (argon2, jose)` | Usa **PyJWT**; o python-jose foi removido (`provedor_token_jwt.py`). |
| `AGENTS.md:50` | Lista "Jose" entre libs proibidas no domínio | O contrato do import-linter proíbe `jwt` (PyJWT), não `jose`. |
| `DOCUMENTACAO_DE_ENGENHARIA.md:917,935` | UC12 é rotina diária automática, alerta "exatamente uma vez" | Sem agendador; modo manual repete alerta (E-02/E-04). |
| `DOCUMENTACAO_DE_ENGENHARIA.md:91` (RNF01) | "WebSockets e mensageria assíncrona" | Não há mensageria; publicador em memória. |
| `domain/ocorrencia/status.py` | `EXCLUIDA` "terminal absoluto" | Ausente de `ESTADOS_TERMINAIS` (E-10). |
| `PLANO_REFATORACAO_2026-11.md` §1 | "Checagens de papel escritas à mão: 0" | Ver 5.1. |
| `settings.py` | `simulador_passo_destino_metros` (35 m) **e** `simulador_velocidade_kmh` (120 km/h) | Dois parâmetros para a mesma grandeza (deslocamento por tick); ambos são passados ao simulador. |

### 5.4 Inconsistências internas de nomenclatura

- Chaves de i18n misturam inglês e português: `ocorrencia.not_found` **e** `ocorrencia.nao_encontrada` (esta última inexistente nos locales), `generic.not_found`, `auth.unauthorized` × `laudo.nao_encontrado`, `medida.nao_encontrada`.
- Tipos de evento em dois estilos: `OcorrenciaValidada`/`PosicaoAtualizada` (PascalCase, no domínio) × `NOTIFICACAO_EMITIDA`/`ALERTA_CRITICIDADE`/`MEDIDA_VENCIMENTO_ALERTA` (SCREAMING_CASE, montados nos casos de uso).
- `papel_destinatario` fica em `dados` na notificação, mas em `dados.dados` no alerta de criticidade (`audiencia.py`: `_destinatario_da_notificacao` × `_alerta_criticidade`).
- Sufixo `UseCase` em notificação, inteligência, interagências e alerta; ausente nos demais (já citado no plano).
- Ordem dos parâmetros dos construtores varia sem critério: `RegistrarOcorrenciaPolicial(repositorio, uow, relogio, gerador, auditoria)` × `InstaurarInquerito(inqueritos, ocorrencias, gerador, relogio, uow, auditoria)` × `EmitirCredencialTelemetria(viaturas, credenciais, auditoria, uow, relogio)`. Isso obriga o `di.py` a conhecer cada assinatura (ver 7.1).

---

## 6. Acoplamento e arquitetura

### A-01 · `di.py` como *God Module* com efeitos colaterais no import — **Alta (manutenibilidade)**
`infrastructure/di.py` (1166 linhas) conhece **todas** as portas, adapters e casos de uso; e no import:
- cria o engine, singletons, limitadores, cliente SMTP, gerenciador WebSocket;
- monta `simulador`, `gerador_ocorrencias` e `orquestrador_despacho` com `AsyncSessionLocal`.

Qualquer `import` de router (ou de teste que importa router) dispara esse grafo inteiro. Os routers importam `infrastructure.di` diretamente (acoplamento adapter → composition root), e `deps.py` também. O plano prevê dividir em `providers/*`; falta também mover a criação dos singletons para o `lifespan`.

### A-02 · Adapters de saída dentro de `adapters/inbound/simulador` — **Média**
`roteador.py` (cliente HTTP do OSRM) e `resolvedor_destino.py` (leitura de repositórios) são **driven adapters**, mas moram em `inbound`. A abstração `Roteador(ABC)` é declarada no próprio adapter, não em `application/ports/outbound`. O contrato "adapters de entrada não acessam banco" só passa porque usa `allow_indirect_imports = true` e o acesso vem por fábricas do `di.py`.

### A-03 · Dois mecanismos para resolver o destino da viatura — **Média**
`di.py:montar_simulador` define `destino_de` dentro de `contexto()` (ordem ativa → ocorrência → coordenada) **e** injeta `ResolvedorDestinoSessao(contexto_destinos)`, que faz o mesmo com outra sessão. Lógica de negócio (qual é o destino de uma viatura) escrita duas vezes, fora de `application/`.

### A-04 · Regra de negócio na borda HTTP — **Média**
- `viaturas_router.py:162-189`: decide ligar o orquestrador conforme `settings.despacho_automatico_ligado`, bloqueia simulador em produção e monta `dict` de status.
- `laudos_router.py:150-175` e `evidencias_router.py`: validação de tamanho de upload duplicada nos dois routers e de novo no caso de uso de evidência.
- `exportacao_csv.py` importa `mascarar_cpfs` de `infrastructure.logging`: regra de LGPD (mascaramento de CPF) vive em infraestrutura de log e é consumida por adapter HTTP. O lugar natural é `domain/shared/documentos.py`, que já trata CPF.

### A-05 · Casos de uso importando outros casos de uso — **Média**
`despachar_viatura.py` importa `carregar_ou_404` de `ocorrencia.consultar_ocorrencias` e `carregar_viatura, para_output` de `viatura.gerir_viaturas`; `revisar_ocorrencia.py` idem. Já registrado no plano (Onda 2), confirmado.

### A-06 · Armazenamento e limite compartilhados entre evidência e laudo — **Baixa**
O laudo usa `get_armazenamento_arquivos` (instância `armazenamento_evidencias`) e `settings.evidencias_tamanho_maximo_bytes`. Laudos e evidências ficam no mesmo diretório e com o mesmo limite, por nome de configuração de outro módulo.

### A-07 · Contratos do import-linter que faltam
Além dos que o plano propõe (http ↛ simulador, outbound ↛ inbound, routers ↛ routers):
- `application` ↛ `application.use_cases.<outro pacote>` (impede A-05);
- `adapters.inbound.http` ↛ `infrastructure.di` exceto por um módulo de dependências (reduz A-01);
- `domain` ↛ `hashlib`/`smtplib`/`urllib` não é necessário, mas `application` usando `hashlib` diretamente (`anexar_laudo.py`) indica que o hash deveria ser porta ou serviço de domínio, como na evidência.

---

## 7. Redundância e padrões de projeto recomendados

Cada item descreve o problema e o padrão sugerido. Itens já presentes no plano estão marcados **[plano]**; os demais são novos.

### 7.1 Composition root — *Parameter Object* / *Builder* / *Provider*
- Repetição: `relogio`, `uow`, `auditoria` e `publicador` aparecem em quase todos os ~70 `get_*`; os `_deps_*` devolvem `tuple` posicional e alguns consumidores descartam campos (`repositorio, uow, relogio, auditoria, _ = deps`).
- `montar_gerador` constrói `RegistrarOcorrenciaPolicial` com os mesmos 5 argumentos **duas vezes** (ramo com e sem usuário) e reimporta `Ator`, já importado no topo.
- `montar_orquestrador_despacho` instancia `OcorrenciaRepositorioSQLAlchemy(session)` e `ViaturaRepositorioSQLAlchemy(session)` **três vezes** cada, e `UnidadeDeTrabalhoSQLAlchemy`/`AuditoriaSQLAlchemy` duas vezes, na mesma sessão. O controle de versão otimista é rastreado **por instância de repositório** (`_versoes_carregadas`); instâncias distintas na mesma sessão enfraquecem a verificação (a esperada cai no valor do banco).
- Providers mortos: `get_criar_notificacao` e `get_gerador_ocorrencias` não são usados por nenhum router, teste ou script; `CriarNotificacaoUseCase` só existe para testes.
- **Padrão:** `ContextoSessao` (dataclass com os repositórios de uma sessão, criados uma vez) **[plano]** + `ServicosTransversais` (relógio, auditoria, UoW, publicador) passados como um objeto; construtores dos casos de uso com ordem padronizada.

### 7.2 Casos de uso — *Template Method* e *Null Object*
- **[plano]** `ComandoAuditado` para o ciclo papel → carregar → aplicar → salvar → auditar → commit → publicar.
- **Novo:** `uow: UnidadeDeTrabalho | None` gera **dois ramos idênticos** (com e sem UoW) em `MarcarNotificacaoLida`, `MarcarTodasNotificacoesLidas`, `CriarNotificacao`, `EmitirAlertaCriticidade`, `ConfirmarCiencia`, `Enviar/ResponderComunicacao` e no alerta de vencimento — o mesmo bloco de auditoria aparece duplicado palavra por palavra em `calcular_areas_risco.py` (linhas 162-187 e 229-262). O plano pede "UoW obrigatório"; o padrão *Null Object* (`UnidadeDeTrabalhoNula`) resolve os testes sem condicional.
- **Novo:** `papel_str = ator.papel.value if hasattr(ator.papel, "value") else str(ator.papel)` aparece 2 vezes — `Ator.papel` é sempre `Papel`; o `hasattr` é código defensivo morto.

### 7.3 Publicação de eventos — *Transactional Outbox* ou "publicar após commit"
Os casos de uso publicam manualmente após o commit, mas sem garantia estrutural: o alerta de vencimento publica antes (E-02). **Padrão:** a UoW acumula eventos (`uow.registrar_evento(e)`) e o publicador só os despacha no `commit()` bem-sucedido. Elimina a classe de bug de E-02 e simplifica todos os casos de uso que publicam.

### 7.4 Notificações — *Factory* de notificações por tipo
`Notificacao.criar(...)` é montada à mão em revisão, alerta de vencimento, alerta de criticidade, envio e resposta de ofício, cada uma com título, link e metadados próprios. Uma `FabricaNotificacoes` no domínio (`para_autor_da_revisao`, `para_vencimento_medida`, `para_resposta_oficio`...) centraliza textos, links de rota (`ROTA_MINHAS_OCORRENCIAS`, `"/medidas"`, `"/painel"`, `"/interagencias?oficio=..."`) e prioridade, e permite i18n das mensagens.

### 7.5 Geração de documentos e e-mail — *Template* fora do caso de uso **[plano parcial]**
`_corpo_html`/`_corpo_texto` (≈40 linhas de HTML com estilos inline) vivem no caso de uso. O plano diz "HTML do e-mail vai para um adapter"; recomenda-se uma porta `RenderizadorMensagem` com template por tipo.

### 7.6 Eventos — *Enum* + *Registry* de audiência
`audiencia.py` mantém `EVENTOS_OPERACIONAIS` (13 strings) e `_REGRAS` (4 strings) que precisam bater, letra por letra, com as strings espalhadas pelo domínio e pelos casos de uso; o frontend repete as mesmas strings em `types/api.ts`. **Padrão:** `TipoEvento(str, Enum)` em `domain/shared/eventos.py`, fábricas de evento só no domínio (`domain/*/eventos.py`, como já é feito para ocorrência e viatura) e o mapa de audiência indexado pelo enum. Um tipo novo sem regra passa a ser detectável por teste.

### 7.7 Permissões no frontend — *Single Source of Truth*
A matriz de papéis aparece em `App.tsx`, `Sidebar.tsx` (cópia literal) e em `tem(...)` espalhados (`PainelTaticoPage`, `LaudosPage`, `MedidasProtetivasPage`, `InqueritosPage`, `InicioPage`, `BuscaGlobal`). **Padrão:** um módulo `permissoes.ts` espelhando `Permissao` (ou, melhor, o backend devolvendo as permissões do usuário no login/`/me`) e uma tabela única de rotas consumida por `App.tsx` e `Sidebar.tsx`. Elimina a divergência de 5.2.

### 7.8 Geradores de número — *Strategy* parametrizada **[plano]**
Seis adapters com UPSERT idêntico (`gerador_numero_laudo_sqlalchemy.py` etc.) e seis portas. Confirmado.

### 7.9 Mapeadores e repositório versionado — *Data Mapper* + *Template Method* **[plano]**
Oito repositórios sem mapper e cinco copiando o controle de versão. Confirmado.

### 7.10 Scripts de cadastro de issues — remoção ou consolidação
`scripts/cadastrar_issues_completo.py` (671 linhas), `cadastrar_issues_github.py` (432) e `cadastrar_novas_issues.py` (254) repetem cliente HTTP, autenticação e listas de issues. São ferramentas de uso único; sugerem-se um script parametrizado por arquivo de dados ou a remoção do repositório.

### 7.11 Prioridade de notificação × prioridade de ocorrência
`domain/notificacao/entity.py` mantém `PrioridadeNotificacao` (`BAIXA`, `MEDIA`, `ALTA`, `CRITICA`) e `NivelCriticidadeAlerta` (`ALTA`, `CRITICA`), além de `domain/shared/prioridade.Prioridade`. O plano declarou "escala única"; a notificação ficou de fora. Avaliar se `NivelCriticidadeAlerta` e `PrioridadeNotificacao` podem compor a escala compartilhada.

---

## 8. Qualidade de código (Clean Code / tipagem)

| # | Achado | Local |
| :-- | :--- | :--- |
| Q-01 | Casos de uso devolvem `dict` em vez de DTO (alerta de vencimento, alerta de criticidade, áreas de risco); o router faz `Schema(**res)`. Quebra a regra de DTOs entre camadas. **[plano: 12 portas]** | `emitir_alerta_vencimento.py`, `calcular_areas_risco.py` |
| Q-02 | `CalcularAreasRisco.executar` com ~85 linhas, aninhamento de 4 níveis, `list[list]` sem tipo e números soltos (1200, 350, 1500, 150, 2, 3). **[plano]** | `calcular_areas_risco.py:41-130` |
| Q-03 | `_processar_alerta_medida` mistura busca de nomes, escolha de destinatário, e-mail, notificação, evento, auditoria e persistência (~100 linhas). **[plano]** | `emitir_alerta_vencimento.py` |
| Q-04 | `calcular_distancia_metros` e `METROS_POR_KM` redefinidos no caso de uso. **[plano]** | `calcular_areas_risco.py:27-33` |
| Q-05 | `except Exception` amplo em 19 pontos (simulador, orquestrador, gerador, roteador, e-mail, motor de conexões, WS). Vários são intencionais e registram `log.exception` (laços de fundo), mas `gerenciador_conexoes.py:66` engole a exceção com `pass`, sem log. | ver grep |
| Q-06 | `# type: ignore[arg-type]` ao passar `WebSocket` onde a assinatura pede `Request` (`tempo_real_router.py:52`): sinal de que `extrair_sessao`/`ip_do_cliente` deveriam aceitar `HTTPConnection` (classe base comum do Starlette). | `deps.py`, `tempo_real_router.py` |
| Q-07 | `# type: ignore[union-attr]` em `servico_proximidade.py:27` — o filtro anterior garante posição, mas o tipo não expressa isso. | `domain/despacho/servico_proximidade.py` |
| Q-08 | `ListarOrdensDespacho`: `max(1, min(input_dto.limit, 500))` com número solto; `consultar_ocorrencias.py` tem `LIMITE_MAXIMO = 200`. Limites de paginação sem padrão. | `despachar_viatura.py` |
| Q-09 | Construtor de `SugerirViaturasProximas` atribui 5 campos numa linha só por tupla; dificulta leitura e diffs. | `despachar_viatura.py` |
| Q-10 | `DespacharViatura` não chama `ocorrencia.exigir_despachavel()` (a sugestão chama); a regra fica implícita nas transições. | `despachar_viatura.py` |
| Q-11 | `ListarNotificacoesUseCase` e `MarcarTodasNotificacoesLidas` sem checagem de permissão nem `ator.exigir` (aceitável por serem do próprio usuário, mas sem docstring explicando). | `gerir_notificacoes.py` |
| Q-12 | Comentários de rastreio de *tickets* no código ("sugestão #12", "iss. 62/63", "Ajuste 8", "issue #54", "N12", "DIV-23") sem link; perdem sentido fora do contexto da equipe. | `di.py`, `main.py`, `settings.py` |
| Q-13 | `settings._validar_seguranca` muta `self.jwt_secret_key` dentro de um validador (efeito colateral silencioso ao trocar segredo vazio pelo de dev). | `settings.py` |
| Q-14 | `Settings` sem `SecretStr` para `jwt_secret_key` e `smtp_senha`. **[plano]** | `settings.py` |

---

## 9. Frontend

| # | Achado | Severidade |
| :-- | :--- | :--- |
| F-01 | Divergência de permissões com o backend (§5.2) e matriz duplicada em `App.tsx`/`Sidebar.tsx`. | Alta |
| F-02 | **Sem ESLint** (nem `eslint-plugin-react-hooks`). Dependências de `useEffect`/`useCallback` não são verificadas; existem 2 `eslint-disable` órfãos (sem ESLint configurado, são comentários mortos). | Média |
| F-03 | **707** ocorrências de `style={{ ... }}` (estilos inline), apesar de existir `styles.css` com 2057 linhas. Dificulta tema escuro, consistência e CSP (`style-src 'unsafe-inline'` é exigido por causa disso). **[plano: parcial]** | Média |
| F-04 | Páginas com 800–1362 linhas concentrando estado, chamadas de API, formulários e modais. **[plano]** | Média |
| F-05 | Até três conexões WebSocket simultâneas (`InicioPage`, `PainelTaticoPage`, `EscutaFilaTempoReal`) **e** *polling* de 15 s no `NotificationBell`, além de `setInterval` em `InicioPage` e `PainelTaticoPage`. **[plano]** | Média |
| F-06 | 25 interfaces/tipos declarados dentro de `services/*.ts` e `pages/*.tsx` em vez de `types/` (ex.: `RegistrarOcorrenciaPublicaPayload` em `services/api.ts`). `api.ts` mistura cliente HTTP e serviço de ocorrência pública. **[plano]** | Baixa |
| F-07 | Cobertura de testes unitários mínima: 16 testes, todos em `utils/`; nenhum hook, serviço ou componente testado. Cypress cobre 7 fluxos; faltam inquéritos, laudos, medidas e interagências. **[plano: Cypress]** | Média |
| F-08 | `sessao.idioma()` lê `localStorage` a cada requisição (interceptor), enquanto `i18n.ts` já conhece o idioma atual — duas fontes para o mesmo estado. | Baixa |
| F-09 | `ClienteTempoReal.fechar()` chama `onEstado('desconectado')` depois do *unmount* do componente (o `setEstado` vem do hook). Inofensivo no React 18, mas é atualização de estado em componente desmontado. | Baixa |
| F-10 | CSP com `ws: wss:` genéricos (S-09). | Baixa |

---

## 10. Testes

| # | Achado |
| :-- | :--- |
| T-01 | Nenhum teste cobre os bugs E-01, E-02, E-05, E-07, S-01, S-02: os 930 testes passam com eles presentes. Os testes de regressão naturais são: área de risco ignora `EXCLUIDA`; alerta manual em medida revogada falha; ciência de notificação alheia responde 404; `X-Forwarded-For` forjado não altera o IP. |
| T-02 | `CriarNotificacaoUseCase(repo, pub, rel)` é instanciado nos testes **sem UoW** — o teste exercita justamente o ramo que o plano quer remover; ao tornar a UoW obrigatória, esses testes mudam de assinatura. |
| T-03 | Fakes definidas fora de `tests/fakes/` em pelo menos 10 arquivos (`test_gerador_ocorrencias.py`, `test_simulador_destino.py`, `test_eventos_e_websocket.py`, `test_enviador_email_smtp.py`, `test_resolvedor_destino_simulador.py`, `test_emitir_alerta_vencimento.py`, `test_anexar_evidencia.py`, `test_acessar_evidencia.py`, `test_buscar_conexoes_inquerito.py`, `test_inquerito_vinculos_e_conexoes.py`). **[plano]** |
| T-04 | A cobertura é medida só em `domain/` e `application/`. `adapters/` (routers, repositórios, WebSocket, segurança) não entra no relatório, e é onde estão S-02, S-03 e A-04. |
| T-05 | Os 13 testes E2E são pulados sem servidor; localmente a suíte "verde" não exercita E2E. No CI rodam (`SGOPI_E2E_STRICT=1`). |
| T-06 | Locais com cobertura parcial relevante: `linha_do_tempo.py` (82%), `solicitar_laudo.py` (83%), `anexar_evidencia.py` (85%), `anexar_laudo.py` (87%), `baixar_laudo.py` (88%), `domain/despacho/entity.py` (88%). |
| T-07 | O "modo automático" do alerta de vencimento não tem teste de volume (> 500 medidas) que revele o truncamento silencioso. |

---

## 11. Build, dependências e higiene do repositório

| # | Achado |
| :-- | :--- |
| H-01 | `backend/package-lock.json` vazio (`"packages": {}`) versionado num projeto Python — resíduo de `npm` rodado na pasta errada. |
| H-02 | `.gitignore` ignora `*.lock`, mas `backend/uv.lock` é versionado (adicionado com `-f`). Se o lockfile for apagado e regenerado, o novo será ignorado silenciosamente. A regra deveria excluir explicitamente `uv.lock`. |
| H-03 | Dependência de desenvolvimento `httpx2>=2.13.1` ao lado de `httpx` (transitivo), enquanto os testes importam `httpx`. O comentário diz que resolve um aviso. Vale confirmar a procedência e a manutenção do pacote (risco de cadeia de suprimentos) e se ele é de fato necessário. |
| H-04 | Sem `.python-version`: localmente o `uv` resolveu Python 3.14.5, o CI usa 3.13. Diferença de comportamento passa despercebida (ex.: avisos de depreciação, `asyncio`). |
| H-05 | Versão da API fixa em `main.py` (`version="0.2.0"`) e do projeto em `pyproject.toml` (`0.1.0`) — divergentes. |
| H-06 | `.cursorrules` e `.github/copilot-instructions.md` repetem regras do `AGENTS.md` (e o Copilot está em inglês, o restante em português). **[plano]** |
| H-07 | `ruff` com `UP042` ignorado (`(str, Enum)` em vez de `StrEnum`): decisão documentada, mas deixa 20+ enums com `str()` diferente do valor, armadilha conhecida em f-strings e logs. |
| H-08 | O pre-commit e o CI não rodam ESLint nem testes do frontend no hook (só `tsc`). |

---

## 12. Relação com o `PLANO_REFATORACAO_2026-11.md`

O plano existente é sólido e cobre boa parte da dívida estrutural. Esta análise:

**Confirma (já no plano):** `di.py` em providers; `ComandoAuditado`; `obter_ou_falhar`; mapeadores; UoW obrigatória; Output DTOs; motor de conexões e `ParametrosAreasRisco`; `METROS_POR_KM`; decomposição de funções longas; gerador sequencial único; repositório versionado; schemas e conversores HTTP; `SecretStr`; simulador sem padrões duplicados; `<TempoRealProvider>`; `<Modal>`; quebra de páginas; 36 chaves de i18n ausentes (conferido: são exatamente 36, iguais em `pt` e `en`); fakes consolidadas; regras de agentes como ponteiros.

**Acrescenta (não está no plano):**
- Bugs: E-01 (status e `LIMIT` nas áreas de risco), E-02 (ordem transacional do alerta), E-03 (SMTP síncrono), E-04 (UC12 sem rotina), E-05 (perito sobrescrito, arquivo antes da validação, PDF sem *magic bytes*), E-06 (órfãos de evidência), E-07/S-01 (ciência sem destinatário), E-08 (resposta sem evento), E-10 (transições paralelas).
- Segurança: S-02 (`X-Forwarded-For`), S-03 (memória do limitador), S-04 (tempo de login), S-05 (WS com usuário desativado), S-06 (áreas de risco sem permissão), S-07 (departamento declarado), S-08 (casos de uso sem `exigir`), S-09 (CSP).
- Inconsistências: matriz de permissões do frontend (5.2), `exigir_papel` remanescente (5.1), documentação desatualizada (5.3), nomenclatura de eventos e chaves (5.4).
- Padrões: *Outbox*/publicar no commit (7.3), *Factory* de notificações (7.4), *Enum* de eventos (7.6), fonte única de permissões no frontend (7.7), *Null Object* da UoW (7.2).
- Higiene: H-01 a H-05, H-07, H-08; F-02 (ESLint), F-07 (testes de frontend).

**Corrige uma métrica do plano:** "Checagens de papel escritas à mão: 0" e "Tuplas de papéis duplicadas: 0" — há 7 casos de uso e 12 rotas usando `exigir_papel(Papel.X)` fora do catálogo `Permissao`, e uma tupla `papeis: tuple[Papel, ...]` em `_DecisaoBase`.

---

## 13. Priorização sugerida

| Ordem | Itens | Motivo |
| :-- | :--- | :--- |
| 1 | S-01, S-02, E-01, S-06 | Segurança e dados incorretos visíveis a usuários; correções pequenas e localizadas. |
| 2 | E-02, E-05, E-06, S-08 | Integridade da auditoria (RNF03) e da custódia de documentos. |
| 3 | 5.2 / F-01 / 7.7 | Usuários com permissão real não conseguem usar telas; a Onda 0 declarou corrigido. |
| 4 | E-03, E-04, S-03, S-05 | Disponibilidade e aderência ao requisito UC12. |
| 5 | 7.3 (eventos no commit), 7.6 (enum de eventos), 5.1 (`exigir_papel` → `Permissao`) | Previne a reincidência das classes de bug acima. |
| 6 | Ondas 2–5 do plano + H-*, F-02, T-* | Dívida estrutural já mapeada. |

Cada correção de bug deve entrar com teste de regressão (T-01), como já exige o plano.

---

## 14. O que ficou de fora (fora do escopo deste prompt)

O pedido foi uma varredura **somente leitura** com relatório. Por isso, ficaram explicitamente fora:

1. **Qualquer alteração de código, teste, configuração, migração ou lógica**, inclusive as correções óbvias apontadas acima. Nenhuma proposta foi implementada nem há *patch* anexo.
2. **Geração de código de exemplo**: os padrões de projeto estão descritos em texto; não há trechos de implementação propostos.
3. **Execução contra banco PostgreSQL real e testes E2E**: os 13 testes E2E e os 7 specs Cypress não foram executados (exigem backend em `:8000`, banco semeado e navegador). Não foi rodado `alembic upgrade/check` contra Postgres 16.
4. **Teste de intrusão / exploração ativa**: os achados de segurança vêm de leitura de código; nenhum foi explorado contra uma instância em execução.
5. **Auditoria de dependências com ferramentas** (`npm audit`, `pip-audit`, verificação de procedência de `httpx2`): apenas apontadas para verificação.
6. **Perfil de desempenho e carga** (consultas N+1 medidas, latência do WebSocket, tamanho do bundle): os pontos de desempenho citados são inferidos do código, não medidos.
7. **Revisão linha a linha de todos os 595 arquivos**: as páginas grandes do frontend (`InqueritosPage`, `MedidasProtetivasPage`, `TrilhaAuditoriaPage`, `ComunicacaoInteragenciasPage`, `PainelTaticoPage`), `styles.css`, os componentes visuais (`WebThreads`, `SplitFlapText`, `GlideSelect`, `SpringCheck`), o motor de conexões (`buscar_conexoes.py`), o simulador/orquestrador, as 17 migrações Alembic, os arquivos de locale do frontend e a suíte de testes foram analisados por varredura de padrões e amostragem, não integralmente.
8. **Validação de conteúdo jurídico e de negócio** (Lei 11.340, prazos de medidas, famílias criminais do motor de conexões, textos de e-mail oficial): fora da competência de uma revisão de código.
9. **Diagramas UML e a documentação de engenharia em profundidade**: só foram conferidas as afirmações que contradizem o código (§5.3); a revisão completa dos diagramas já está prevista na Onda 5 do plano.
10. **Acessibilidade (a11y), UX e design visual do frontend**.
11. **Ampliação de escopo funcional**: conforme o `AGENTS.md` §1, nenhuma recomendação aqui propõe requisito novo; itens como agendador do UC12 são apontados como divergência com a documentação existente, cuja decisão (implementar ou ajustar o documento) cabe à equipe.
12. **Wiki do GitHub, issues e histórico de PRs**: não foram consultados.
