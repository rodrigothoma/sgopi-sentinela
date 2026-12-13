# Análise arquitetural do RP4 e caminho para o RP5

Documento de apoio à apresentação de encerramento do RP4 (Resolução de Problemas IV, AL0343, UNIPAMPA Alegrete).
Responde aos pontos pedidos pelo professor: decisões arquiteturais, host em nuvem com custos, topologia para o
perfil TechLead, microsserviços, reavaliação do banco de dados, autenticação e autorização, padrões de API e
nomenclatura de erros. Os slides (`index.html`) e o roteiro (`ROTEIRO.md`) saem daqui.

Retrato do código em 13/12/2026 (branch `fade`, com a `dev` integrada):

| Parte | Tamanho | Testes |
|---|---|---|
| Backend (FastAPI, hexagonal) | ~22 mil linhas, 18 routers, ~78 endpoints + 1 WebSocket, 23 tabelas, 18 migrações | 1280 pytest (unitários + integração) + 13 E2E de API; 4 contratos do import-linter |
| Frontend (React + TS + Leaflet) | ~17 mil linhas, 20 páginas | 81 Vitest + 60 Cypress em 13 specs |
| Mobile (Flutter, Android) | ~18 mil linhas, 11 features | 193 testes, incluindo o teste de arquitetura e o de traduções |
| CI (GitHub Actions) | 4 jobs: backend, migrações no PostgreSQL 16, frontend, mobile (gera APK) | — |

---

## 1. Decisões arquiteturais tomadas no RP4

### 1.1 Linha do tempo

| Quando | Decisão | Motivo |
|---|---|---|
| 30–31/08 | **Java 21 + Spring Boot → Python + FastAPI** | Equipe mais produtiva em Python; FastAPI tem WebSocket nativo, validação com Pydantic e OpenAPI automático. Menos cerimônia para um MVP em poucas semanas. |
| 11/09 | **Firebase Firestore → PostgreSQL 16** | O domínio é relacional (ocorrência → envolvidos, evidências, ordens, inquéritos) e precisa de transação ACID, integridade referencial e trilha append-only garantida pelo banco. |
| 12–13/09 | **Arquitetura hexagonal** (Ports & Adapters) num **monólito modular** em monorepo | Domínio policial testável sem banco e sem framework (RNF05); WebSocket, HTTP, simulador de GPS e app mobile entram como adaptadores. |
| 14/09 | **Ata de decisões DEC-01 a DEC-15** | Formalizou: PostgreSQL + SQLAlchemy async + Alembic (DEC-01), máquina de estados única da ocorrência (DEC-02), Haversine sobre posição de até 60 s (DEC-05), WebSocket nativo com publicador em memória e broker só depois do MVP (DEC-06), hash SHA-256 no lugar de ICP-Brasil (DEC-09), UUID v4 como chave (DEC-10), telemetria como adaptador de entrada (DEC-13), sem PostGIS para manter a proximidade como regra de domínio testável (DEC-14). |
| out–nov | **RBAC por permissão** (`domain/usuario/permissoes.py`), eventos de auditoria tipados (48 classes), versão otimista (mixin `Versionado`) | Trocar quem pode fazer o quê vira uma linha; auditoria com catálogo gerado das classes; conflito de edição concorrente vira HTTP 409. |
| nov–dez | **App Flutter** como mais um adaptador de entrada da mesma API `/v1` | O núcleo não mudou para ganhar um cliente novo: é a prova prática da hexagonal. |

### 1.2 O que repensamos agora (entrada do RP5)

1. **Estado em memória no processo.** Publicador de eventos do WebSocket, limitador de tentativas e simuladores
   rodam dentro da API. Isso funciona com **uma réplica** e quebra com duas: um cliente ligado na réplica B não vê
   o evento gerado na A. Como tudo está atrás de portas (`PublicadorEventos`, limitador), a evolução é trocar o
   adaptador por Redis Pub/Sub, sem mexer em domínio nem casos de uso.
2. **Arquivos em disco local.** Evidências e laudos vão para `storage/` (`ArmazenamentoDisco`). Em contêiner
   efêmero isso se perde. Evolução: adaptador S3 para a porta `ArmazenamentoArquivos`.
3. **Sem Dockerfile.** O `docker-compose.yml` sobe só o PostgreSQL. Para implantar precisamos de imagem do backend
   e build estático do frontend.
4. **Dívida registrada pela própria equipe.** A revisão crítica de 07/12 (`REVISAO_CRITICA_UNIFICADA_2026-12-06.md`)
   lista achados abertos, entre eles trabalho da Onda 2 apagado por um merge (N-26), funções longas e o `di.py`
   com ~1170 linhas. É o insumo natural da manutenção evolutiva.

---

## 2. Hospedagem em nuvem

### 2.1 Requisitos que guiam a escolha

- **Dados policiais e LGPD:** preferir datacenter no Brasil (residência de dados, latência baixa para viaturas e
  Central).
- **WebSocket de longa duração** para o painel tático e o app (não serve plataforma que corta a conexão em minutos).
- **PostgreSQL gerenciado**, com backup automático e restauração para um ponto no tempo.
- **Armazenamento de objetos com imutabilidade** para evidências (combina com a cadeia de custódia append-only).
- **Uma réplica da API** hoje (ver 1.2), com caminho claro para escalar.
- Custo baixo no piloto e créditos estudantis, se houver.

### 2.2 Comparação (preços de dezembro/2026, em USD ou EUR por mês, sem impostos)

Valores de referência levantados em páginas oficiais e em rastreadores de preço; confirmar na calculadora de cada
provedor antes de contratar. Em São Paulo a AWS custa cerca de 1,5 a 2 vezes o preço da Virgínia.

| Provedor | Região no Brasil | Composição para o SGOPI | Custo estimado | WebSocket | Observações |
|---|---|---|---|---|---|
| **AWS** | Sim (sa-east-1) | Piloto: Lightsail/EC2 pequeno + RDS PostgreSQL db.t4g.micro (~US$ 25) + S3 (US$ 0,0405/GB) + CloudFront | **~US$ 45–55** | ALB e EC2 sem limite prático | Produção (Fargate + ALB + RDS Multi-AZ ~US$ 50): **~US$ 130–160**. AWS Academy para estudantes. |
| Google Cloud | Sim (southamerica-east1) | Cloud Run (instância mínima 1) + Cloud SQL + Cloud Storage | ~US$ 40–70 | Até 60 min por conexão, depois reconecta | Precisa fixar 1 instância por causa do estado em memória. |
| Azure | Sim (Brazil South) | App Service B1 + PostgreSQL Flexible B1ms + Blob Storage | ~US$ 45–70 | Suportado | Azure for Students (US$ 100 de crédito). |
| DigitalOcean | Não (mais perto: Nova York) | Droplet 2 GB + Managed PostgreSQL (US$ 15) + Spaces (US$ 5) | ~US$ 32 | Suportado | Barato e simples; dados fora do Brasil. Crédito do GitHub Student Pack. |
| Hetzner | Não (Alemanha, Finlândia, EUA, Singapura) | VPS CX23/CPX22 (€ 5,49–19,49) + Object Storage (€ 6,49) + PostgreSQL instalado por nós | ~€ 15–30 | Suportado | O mais barato, mas sem banco gerenciado, preços subiram duas vezes em 2026 e a latência até o Brasil passa de 200 ms. |
| Vercel | Não para dados | Só o frontend estático | US$ 0–20 | Conexão limitada à duração da função e sem fixar instância | Não serve para o backend com WebSocket e estado em memória. Pode hospedar o SPA. |

### 2.3 Escolha: AWS em São Paulo (sa-east-1)

Motivos, em ordem de peso:

1. **Dados no Brasil.** Informação policial com CPF, vítimas e evidências: residência no país reduz risco jurídico
   (LGPD) e latência.
2. **Serviços que casam com requisitos já implementados:** RDS PostgreSQL (o banco que já usamos, com backup e
   PITR), **S3 Object Lock** para evidências imutáveis (RNF03), ALB com WebSocket nativo e TLS gratuito (ACM),
   Secrets Manager para `JWT_SECRET_KEY` e `TELEMETRIA_SEGREDO_DISPOSITIVOS`.
3. **Caminho de crescimento sem trocar de provedor:** ElastiCache (Redis) para o publicador e o limitador, réplica
   de leitura no RDS, ECS com mais tarefas.
4. **Custo:** não é o mais barato. DigitalOcean e Hetzner custam menos da metade, mas não têm região no Brasil e
   (no caso da Hetzner) exigem administrar o banco. O piloto na AWS fica perto de US$ 50/mês, coberto por créditos
   acadêmicos.
5. **Diagramas:** o professor indicou o Workload Discovery on AWS para gerar a topologia a partir da conta.

### 2.4 Topologia (perfil TechLead)

```
Usuários (web)  ─┐                         ┌─> S3 (SPA estático)  [build do Vite]
Celulares (app) ─┼─> Route 53 ─> CloudFront ┤
Terminais VTR   ─┘                         └─> ALB (HTTPS + WSS, certificado ACM)
                                                   │  VPC sa-east-1
                                                   ▼  sub-rede pública / grupo de segurança
                                         ECS Fargate: API FastAPI (1 tarefa hoje)
                                          │      │           │            │
                         Secrets Manager ─┘      │           │            └─> CloudWatch Logs (JSON, request_id)
                                                 ▼           ▼
                                  RDS PostgreSQL 16     S3 evidências (Object Lock, SSE-KMS)
                                  (sub-rede privada,
                                   backup + PITR)
RP5:  ElastiCache Redis (pub/sub + limitador)  →  2+ tarefas no ECS  ·  worker separado para simulador/agendador
```

Pontos que o TechLead precisa enxergar: o que é público (CloudFront, ALB) e o que é privado (RDS); onde ficam os
segredos; o que impede escalar hoje (estado em memória) e qual peça destrava isso (Redis).

### 2.5 Estratégia de implantação

- **Hoje (1 réplica):** *recreate/rolling* com uma tarefa. A troca derruba as conexões WebSocket por segundos; web e
  app já reconectam sozinhos (o app com espera crescente).
- **Com Redis (RP5):** *blue/green* no ECS com CodeDeploy atrás do ALB; *canary* para mudanças de risco.
- **Migrações:** Alembic no padrão *expand/contract* (adicionar coluna, implantar, remover depois), para a versão
  antiga e a nova conviverem durante a troca. O CI já testa upgrade → downgrade → upgrade.
- **Pipeline:** o GitHub Actions já roda arquitetura, testes e build; falta publicar a imagem no ECR e implantar.

---

## 3. Microsserviços ou monólito modular?

Ficamos com o **monólito modular hexagonal**, e é uma decisão consciente:

- Equipe de 6 pessoas, um único banco transacional e fluxos que atravessam módulos na mesma transação (validar
  ocorrência gera hash, histórico, auditoria e evento). Separar isso exigiria sagas e consistência eventual sem
  ganho real nessa escala.
- Os **contextos delimitados do DDD já existem como módulos**: `ocorrencia`, `despacho`, `viatura`, `inquerito`,
  `laudo`, `medida_protetiva`, `interagencias`, `notificacao`, `auditoria`. O import-linter impede que se misturem.
- Se um dia precisar extrair, o candidato é **telemetria + tempo real** (muita escrita, pouca regra, escala
  diferente do resto), conversando com o núcleo por eventos. Fazer isso antes de ter o problema é a armadilha
  descrita no vídeo recomendado.

---

## 4. Reavaliação do banco de dados

### 4.1 Cenários de escala

Hoje a viatura guarda só a **última posição** (UPDATE na própria linha), sem histórico de trajeto.

| Cenário | Usuários | Viaturas | Ocorrências/ano | Telemetria (1 posição a cada 5 s) | Volume em 5 anos |
|---|---|---|---|---|---|
| Piloto municipal (Alegrete) | ~100 | 30 | ~5 mil | 6 UPDATE/s | < 5 GB |
| Regional (fronteira oeste) | ~1.000 | 200 | ~60 mil | 40 UPDATE/s | ~30 GB + evidências no S3 |
| Estadual (RS) | ~20.000 | 2.500 | ~1,5 milhão | 500 UPDATE/s | ~500 GB; com histórico de trajeto, ~43 milhões de linhas/dia |

### 4.2 Conclusão

- **PostgreSQL continua sendo a escolha certa** nos três cenários para o núcleo: ACID, integridade referencial,
  triggers append-only na auditoria, lock otimista, JSON quando precisa e ecossistema maduro (RDS, réplicas).
- O que muda com a escala não é o banco principal, e sim **o que sai dele**:
  - telemetria em tempo real no **Redis** (posição atual) e, se o histórico de trajeto virar requisito,
    **particionamento por data ou TimescaleDB** (extensão do próprio PostgreSQL);
  - **réplica de leitura** para indicadores, manchas criminais e exportações;
  - **PostGIS** (DEC-14 em aberto) quando as manchas criminais exigirem índice espacial;
  - arquivos sempre no **armazenamento de objetos**, nunca no banco.
- NoSQL de documentos (como o Firestore que abandonamos) atrapalharia exatamente o que o sistema mais precisa:
  transação entre agregados e trilha de auditoria confiável.

### 4.3 Exercício com a planilha do vídeo

Prompt para usar com a planilha "Board com a tabela comparando os bancos" anexada:

> Sou arquiteto de solução de um sistema de ocorrências policiais (FastAPI + PostgreSQL 16). Entidades: ocorrência
> (com envolvidos, evidências, histórico de status), viatura (posição a cada 5 s), ordem de despacho, inquérito,
> laudo, medida protetiva, auditoria append-only. Requisitos: transações ACID, trilha imutável, consultas
> geográficas por proximidade, painel em tempo real. Usando a planilha anexa, avalie PostgreSQL, MongoDB,
> Cassandra, Redis e um banco de séries temporais em três cenários: (1) 100 usuários, 30 viaturas, 5 mil
> ocorrências/ano; (2) 1.000 usuários, 200 viaturas, 60 mil/ano; (3) 20.000 usuários, 2.500 viaturas, 1,5 milhão/ano
> com histórico de trajeto. Para cada cenário, diga o banco principal, o que deve sair dele e por quê.

---

## 5. Autenticação e autorização

### 5.1 Autenticação (quem é você?)

| Mecanismo | Onde | Detalhe |
|---|---|---|
| Login + senha com **argon2id** | `adapters/outbound/seguranca/hasher_argon2.py` | Mesma resposta para login inexistente e senha errada. |
| **Bloqueio por força bruta** | `use_cases/auth/autenticar_usuario.py` | 5 falhas em 15 min por login+IP → 429 com `Retry-After`; o bloqueio é auditado. |
| **JWT HS256 de 8 h** (um turno) | `provedor_token_jwt.py` | Em produção a aplicação não sobe com segredo fraco. Web guarda em `sessionStorage`; app no Keystore do Android. |
| Revalidação a cada requisição | `adapters/inbound/http/deps.py` | Usuário desativado ou com papel trocado perde a sessão na hora, mesmo com token válido. |
| **Token do WebSocket no subprotocolo** | `websocket/tempo_real_router.py` | Nunca na URL (não vaza em log); `Origin` conferido contra a lista do CORS. |
| **Credencial de dispositivo (HMAC-SHA256)** | `credencial_dispositivo_hmac.py` | O terminal da viatura manda `X-Credencial-Dispositivo`, que só vale para a própria viatura. Máquina não usa login de pessoa. |

### 5.2 Autorização (o que você pode fazer?)

- **RBAC por permissão:** 22 permissões (`Permissao.DESPACHAR_VIATURA`, `GERIR_MEDIDAS`...) mapeadas para 6 papéis
  humanos (Agente, Delegado, Operador da Central, Supervisor, Perito, Escrivão). O cidadão não faz login: o portal
  público registra em nome de um usuário técnico com papel `CIDADAO`, que não recebe nenhuma permissão interna.
- **Dupla checagem:** no router (`exigir_permissao`) e no caso de uso (`ator.exigir`). Negação gera 403 e é
  **registrada na auditoria**.
- **Posse do recurso (ABAC simples):** o Agente só vê as próprias ocorrências; ofícios respeitam nível de sigilo;
  eventos do WebSocket são filtrados por papel.
- **Ajuste feito agora:** a ciência de alerta aceitava o id de qualquer notificação (IDOR, achado S-01). Passou a
  exigir alerta destinado ao ator; fora disso responde 404, sem revelar que o id existe.

### 5.3 O que fica para o RP5

Refresh token curto + revogação (`jti` em lista de bloqueio, logout no servidor), MFA para Delegado e Supervisor,
e login federado (OIDC, por exemplo gov.br) se houver integração institucional.

---

## 6. Padrões de API: checklist dos vídeos extras

As transcrições não puderam ser baixadas; o checklist usa os tópicos que esses vídeos tratam (o "Top 12 Tips for
API Security" é o episódio 84 da ByteByteGo, com lista pública).

### 6.1 Padrões de design

| Padrão | Situação | Onde |
|---|---|---|
| Recursos REST + verbos e status corretos | ✅ | 18 routers em `adapters/inbound/http/v1/` |
| Versionamento | ✅ | Prefixo `/v1` em tudo, inclusive o WebSocket |
| Paginação | 🟡 | `limit`/`offset` + `total` em ocorrências, auditoria, inquéritos, laudos, medidas; frota e usuários sem paginação |
| Filtros e ordenação | 🟡 | Filtros ricos em ocorrências; ordenação por flags, sem `sort=` genérico |
| Formato de erro padronizado | ✅ | `{detail, code, request_id, extra}` traduzido por `Accept-Language` |
| Rate limiting | ✅ | Login, registro público e consultas públicas, com `Retry-After` |
| Correlação de requisições | ✅ | `X-Request-ID` validado, em logs JSON e no corpo do erro |
| Concorrência otimista | 🟡 | `versao` → 409; o cliente só envia a versão na frota |
| Idempotência (`Idempotency-Key`) | ❌ | Reenvio do registro de ocorrência cria duplicata → RP5 |
| Operações longas (202) / webhooks | ❌ | Não há caso de uso que precise hoje |

### 6.2 Top 12 de segurança de API

| Dica | Situação |
|---|---|
| 1. HTTPS | 🟡 Delegado ao balanceador (ALB/ACM); HSTS ligado em produção (ajuste feito agora) |
| 2. OAuth2 | 🟡 Bearer JWT próprio; OIDC fica para integração institucional |
| 3. WebAuthn | ❌ RP5, junto com MFA |
| 4. Chaves de API por nível | ✅ Credencial HMAC por viatura, separada de usuário |
| 5. Autorização | ✅ RBAC + posse + negação auditada |
| 6. Rate limiting | ✅ |
| 7. Versionamento | ✅ |
| 8. Lista de permissões | ✅ CORS por lista, `Origin` no WebSocket, proxies confiáveis para `X-Forwarded-For` |
| 9. OWASP API Top 10 | 🟡 BOLA tratada (posse, 404 sem vazar), cabeçalhos de segurança; revisão crítica lista o resto |
| 10. API Gateway | ❌ ALB faz TLS e roteamento; gateway só se houver consumidores externos |
| 11. Tratamento de erro | ✅ 500 sem stack trace para o cliente, logado com `request_id` |
| 12. Validação de entrada | ✅ Pydantic na borda + invariantes no domínio |

---

## 7. Nomenclatura de erros (DDD)

| Termo do material | No SGOPI | HTTP | Exemplo |
|---|---|---|---|
| **Validation Error** (borda) | `RequestValidationError` do Pydantic → `code: generic.validation_error`, com a lista de campos | 422 | `latitude` com texto; campo obrigatório ausente no JSON |
| **Domain Error / Business Rule Violation** | `DomainError` → `code: generic.regra_negocio` (ajuste feito agora; antes usava a mesma chave do Pydantic) e subclasses com chave própria | 422 | Despachar ocorrência que não está validada (`TransicaoInvalidaError`) |
| **Invariant Violation** | `ValorInvalidoError` / `CampoObrigatorioError` levantados por entidades e Value Objects | 422 | CPF com dígito errado; laudo com hash que não é SHA-256 hexadecimal (invariante restaurada agora) |
| Not Found | `EntidadeNaoEncontradaError` | 404 | Também usado para não revelar recurso de outro dono |
| Unauthorized / Forbidden | `CredenciaisInvalidasError` / `AcessoNegadoError` | 401 / 403 | Token expirado / Agente tentando validar |
| Conflict | `ConflitoError` | 409 | Versão desatualizada; viatura já com ordem ativa |
| Too Many Requests | `MuitasTentativasError` | 429 | Login bloqueado |

Usamos 422 para validação e regra de negócio, como o material admite; o campo `code` diz qual dos dois aconteceu.

---

## 8. Ajustes feitos no fechamento do RP4

| Commit | O quê |
|---|---|
| `fix(inteligencia)` | Ciência de alerta só para o destinatário (IDOR S-01), com teste |
| `fix(laudo)` | Hash do laudo volta a exigir SHA-256 hexadecimal (N-27); `eh_hash_sha256` compartilhado em `domain/shared/integridade.py` |
| `refactor(erros)` | `DomainError` com chave própria `generic.regra_negocio` (pt/en), separada do erro de validação |
| `feat(http)` | Cabeçalhos de segurança em toda resposta (`nosniff`, `X-Frame-Options`, `Referrer-Policy`; HSTS em produção) |

---

## 9. Roadmap do RP5 (manutenção evolutiva)

| Prioridade | Item | Por quê |
|---|---|---|
| 1 | Dockerfile do backend, build do frontend e implantação na AWS (ECR + ECS + RDS + S3) | Sair do localhost |
| 2 | Adaptador S3 para `ArmazenamentoArquivos` (Object Lock) | Evidências imutáveis e fora do contêiner |
| 3 | Redis para `PublicadorEventos` e limitador; simulador e agendador num worker separado | Permitir 2+ réplicas e blue/green |
| 4 | Refresh token + revogação; MFA para Delegado/Supervisor | Sessões mais curtas e revogáveis |
| 5 | `Idempotency-Key` no registro de ocorrência e no despacho | Reenvio de rede não duplica ocorrência |
| 6 | Paginação na frota/usuários e `total` real nas notificações | Consistência da API |
| 7 | Recuperar a Onda 2 apagada (N-26), dividir `di.py`, encurtar funções | Dívida técnica apontada na revisão crítica |
