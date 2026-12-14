# Roteiro da apresentação: SGOPI Sentinela, encerramento do RP4

- **Limite:** 30 min. **Alvo:** ~27 min (≈19 min de slides + ≈8 min de inserções).
- **Slides:** abrir `docs/apresentacao/index.html` no navegador, apertar `F` (tela cheia). Setas ou espaço avançam.
  A URL guarda o slide (`index.html#14` abre no 14).
- **Base do conteúdo:** `ANALISE_ARQUITETURAL_RP4.md` (mesma pasta). Quem tiver dúvida sobre um número, confere lá.

| # | Bloco | Quem | Slides | Tempo |
|---|---|---|---|---|
| 1 | Abertura, produto, escopo, qualidade | Rodrigo | 1–5 | 3 min 30 s |
| 2 | Decisões e reavaliação do banco | Mateus Valau | 6–9 | 3 min |
| 3 | Hexagonal, microsserviços, erros | Matheus Cabral | 10–12 | 3 min |
| A | Vídeo: o código por dentro | Fade Kanaan (voz) | 13 | 2 min |
| 4 | Autenticação, autorização, segurança e padrões de API | Gabriel Ortiz | 14–17 | 4 min |
| 5 | Hospedagem, custos, topologia, implantação | Gustavo Anjos | 18–21 | 3 min 30 s |
| B | Vídeo: o sistema funcionando (web + mobile) | Fade Kanaan (voz) | 22 | 6 min |
| 6 | Ajustes, roadmap do RP5, encerramento | Fade Kanaan | 23–24 | 2 min |
| | | | **Total** | **~27 min 30 s** |

As falas abaixo são um guia: cada um pode dizer com as próprias palavras, mas mantendo o tempo. Ler em voz alta
uma vez com cronômetro antes de gravar ajuda muito.

---

## Bloco 1 · Rodrigo (slides 1–5, 3 min 30 s)

**Slide 1, capa (20 s)**
> "Olá, nós somos a equipe do SGOPI Sentinela, o Sistema de Gestão de Ocorrências Policiais Integradas. Nesta
> apresentação de encerramento do RP4 a gente revisita as decisões de arquitetura que tomamos, escolhe onde o
> sistema seria hospedado e mostra o que muda na manutenção evolutiva do RP5."

**Slide 2, sumário (30 s)**
> "A apresentação tem seis partes. Começamos pelo produto e pela qualidade, depois as decisões que tomamos no
> RP4 e a reavaliação do banco de dados. Em seguida, a arquitetura, a segurança e os padrões de API. Depois,
> onde o sistema seria hospedado e como seria implantado. No fim, o sistema funcionando e o que muda no RP5."

**Slide 3, produto (55 s)**
> "O fluxo principal tem quatro passos. A ocorrência é registrada por um agente em campo ou pelo cidadão no portal
> público. O delegado faz a triagem: valida, devolve para correção ou rejeita. Quando valida, o sistema calcula o
> hash SHA-256 da narrativa, que prova depois que o texto não mudou. A Central acompanha as viaturas ao vivo e
> despacha uma das três mais próximas com GPS recente. A chegada é detectada a 50 metros, ou confirmada pelo
> operador, e o atendimento é encerrado com desfecho. Cada passo fica na trilha de auditoria. Quatro clientes usam
> a mesma API: o web, o app Flutter, o terminal embarcado da viatura e o portal do cidadão."

**Slide 4, escopo (35 s)**
> "O MVP eram três requisitos: RF01, o registro da ocorrência; RF04, a revisão pelo delegado; e RF02, o
> monitoramento por GPS com despacho. Os três estão completos no web e no mobile. Além disso entregamos oito
> extras: apreensões com cadeia de custódia, manchas criminais, inquéritos, laudos, autenticação pública de
> documentos, medidas protetivas, ofícios entre órgãos e notificações ao vivo."

**Slide 5, qualidade (70 s)**
> "Para mudar arquitetura com segurança no RP5, a gente precisa de testes. Hoje são quase 1.300 testes no backend,
> 141 no frontend entre Vitest e Cypress, e 193 no app. Quatro contratos do import-linter quebram o build se
> alguém desrespeitar a regra de ouro que está aqui embaixo: o domínio e a aplicação não importam FastAPI,
> SQLAlchemy nem nenhuma biblioteca externa. O app tem um teste equivalente. É isso que vai deixar a gente trocar
> banco, fila ou nuvem no RP5 sem mexer nas regras de negócio. O CI roda em quatro jobs a cada push: backend, migrações num PostgreSQL de verdade, frontend e
> mobile, que já gera o APK. Com isso, passo para o Mateus, que vai contar como chegamos nessas escolhas."

---

## Bloco 2 · Mateus Valau (slides 6–9, 3 min)

**Slide 6, linha do tempo (50 s)**
> "Em agosto o projeto estava desenhado em Java com Spring Boot. Trocamos por Python com FastAPI porque a equipe
> é mais rápida em Python e o FastAPI já traz WebSocket, validação com Pydantic e documentação OpenAPI. Em
> setembro saímos do Firestore para o PostgreSQL: o domínio é relacional e precisa de transação. Logo depois veio
> a arquitetura hexagonal, e no dia 14 de setembro a ata de decisões formalizou o que estava no código. Entre
> outubro e novembro vieram o RBAC por permissão, os eventos de auditoria tipados e a versão otimista. E o app
> Flutter entrou como mais um adaptador, sem mudar o núcleo."

**Slide 7, ata (40 s)**
> "Algumas decisões da ata seguem valendo. PostgreSQL com migrações testadas no CI. A distância por Haversine
> como regra de domínio. O WebSocket nativo com publicador em memória, deixando o broker para depois do MVP. O
> hash no lugar de certificado ICP-Brasil. A telemetria como adaptador de entrada. E uma que precisamos
> reabrir: não usar PostGIS foi bom para testar sem banco, mas as manchas criminais vão pedir índice espacial."

**Slide 8, cenários (45 s)**

*Antes de gravar:* rodar o exercício com a planilha do vídeo usando o prompt da seção 4.3 de
`ANALISE_ARQUITETURAL_RP4.md` e ajustar números e falas se a LLM apontar algo diferente.

> "O professor pediu para reavaliar o banco escalando usuários e registros. Montamos três cenários e rodamos o
> exercício da planilha comparativa com uma LLM. No piloto em Alegrete, cem usuários e trinta viaturas, menos de 5 GB em cinco anos.
> No regional, mil usuários e duzentas viaturas. No estadual, vinte mil usuários e 2.500 viaturas mandando
> posição a cada cinco segundos: são 500 escritas por segundo, e se guardarmos o trajeto, 43 milhões de linhas
> por dia."

**Slide 9, conclusão (45 s)**
> "A conclusão é que o PostgreSQL fica. Validar uma ocorrência grava hash, histórico e auditoria na mesma
> transação, e isso é o que o relacional faz de melhor. O que muda com a escala é o que sai dele: posição atual
> no Redis, trajeto em partições ou TimescaleDB, réplica de leitura para indicadores, PostGIS para as manchas e
> arquivos no armazenamento de objetos. NoSQL a gente já testou com o Firestore, e perderia justamente a
> transação. Agora o Matheus mostra como a arquitetura permite essas trocas."

---

## Bloco 3 · Matheus Cabral (slides 10–12, 3 min)

**Slide 10, hexagonal (70 s)**
> "No centro está o domínio: entidades, value objects e máquinas de estado, em Python puro. Em volta, a camada de
> aplicação, com os casos de uso e as portas, que são só contratos. Na borda, os adaptadores. Do lado esquerdo
> quem chama o sistema: web, app, terminal da viatura e o simulador de GPS, por HTTP, WebSocket e telemetria. Do
> lado direito o que o sistema usa: PostgreSQL, eventos, arquivos, e-mail. Repare nos dois em amarelo: o
> publicador de eventos em memória e os arquivos em disco são exatamente o que impede rodar várias réplicas na
> nuvem. Como estão atrás de portas, trocar por Redis e S3 é escrever um adaptador novo. Só um arquivo, o
> di.py, liga portas a adaptadores."

**Slide 11, microsserviços (55 s)**
> "Vimos o vídeo sobre a armadilha dos microsserviços e decidimos ficar no monólito modular. Os contextos
> delimitados do DDD já existem como módulos, e o import-linter impede um de mexer no interior do outro. Somos
> seis pessoas, com um banco transacional e fluxos que precisam de uma transação só; separar traria sagas e
> consistência eventual sem ganho. Se um dia for preciso, o candidato é telemetria e tempo real, que tem muita
> escrita, pouca regra e escala diferente do resto."

**Slide 12, erros (55 s)**
> "Sobre a nomenclatura de erros: erro de validação é formato na borda, e quem barra é o Pydantic no adaptador
> HTTP. Erro de domínio é regra de negócio, como despachar uma ocorrência que não foi validada. Violação de
> invariante acontece dentro da entidade ou do value object, como um CPF inválido. Achamos um problema aqui: o
> erro de domínio usava a mesma chave do erro do Pydantic, então o cliente não sabia qual dos dois tinha
> acontecido. Corrigimos: agora o código de resposta diferencia. Vamos ver o código."

### ▶ Inserção A: o código por dentro (slide 13, ~2 min)

Gravação de tela no VS Code feita pelo Fade, com a voz dele (pode gravar a tela primeiro e narrar por cima na edição).
Fonte grande (zoom 150%), barra lateral aberta, tema escuro.

| Mostrar | Falar |
|---|---|
| Árvore `backend/src/` com as 4 pastas abertas | "Estas são as quatro camadas: domain, application, adapters e infrastructure." |
| `domain/ocorrencia/status.py` (tabela de transições) | "A máquina de estados da ocorrência é uma tabela: estado mais operação dá o próximo estado." |
| `application/ports/outbound/armazenamento_arquivos.py` | "Esta é uma porta: o caso de uso sabe que precisa guardar um arquivo, mas não sabe onde." |
| `adapters/outbound/arquivos/armazenamento_disco.py` | "Hoje ela é cumprida em disco. No RP5 vem um adaptador S3 ao lado deste, sem tocar no resto." |
| `infrastructure/di.py`, procurar `ArmazenamentoDisco` | "E aqui, no composition root, é a única linha que muda." |
| `pyproject.toml`, seção `[tool.importlinter]` | "Estes contratos fazem o build falhar se o domínio importar framework." |
| `domain/shared/exceptions.py` | "A hierarquia de erros que acabamos de ver, com a chave de regra de negócio." |
| `mobile/lib/features/painel/` com as 4 pastas | "O app segue a mesma ideia: domain, application, data e presentation." |
| Terminal: `cd backend && uv run pytest -q` (cortar a espera na edição) | "E tudo isso é verificado por testes." |

---

## Bloco 4 · Gabriel Ortiz (slides 14–17, 4 min)

**Slide 14, autenticação (70 s)**
> "Autenticação responde 'quem é você'. No SGOPI pessoas, celulares e viaturas se autenticam de jeitos
> diferentes. A senha é guardada com argon2id, e a resposta é a mesma para login inexistente e senha errada,
> para não revelar quem tem conta. Cinco tentativas erradas em quinze minutos bloqueiam aquele login naquele IP,
> e o bloqueio vai para a auditoria. O token é um JWT de oito horas, um turno, mas o servidor revalida o usuário
> a cada requisição: se ele for desativado, a sessão cai na hora. No WebSocket o token vai no subprotocolo, nunca
> na URL, para não aparecer em log. E o terminal da viatura não usa login de pessoa: tem uma credencial HMAC que
> só vale para aquela viatura."

**Slide 15, autorização (60 s)**
> "Autorização responde 'o que você pode fazer'. Temos 22 permissões para seis papéis, num arquivo só; mudar
> quem pode fazer o quê é uma linha. A checagem acontece duas vezes, no router e no caso de uso, e toda negação
> vira um 403 registrado na auditoria. Além do papel, olhamos a posse: o agente só vê as próprias ocorrências.
> E corrigimos agora uma falha que nossa revisão tinha apontado: a ciência de alerta aceitava o id de qualquer
> notificação. Agora, se o alerta não é para você, a resposta é 404, sem revelar que ele existe."

**Slide 16, segurança de API (55 s)**
> "Comparando com o top 12 de segurança de API: estamos bem em autorização, rate limiting, versionamento, listas
> de origem, validação de entrada e erros que não vazam detalhes internos. HTTPS fica no balanceador da nuvem, e
> acabamos de ligar os cabeçalhos de segurança e o HSTS em produção. O que falta, e vai para o RP5, é MFA ou
> WebAuthn. API Gateway só faria sentido se houvesse consumidores externos."

**Slide 17, padrões de API (55 s)**
> "Nos padrões de design de API: tudo está sob /v1, o erro tem formato único com código e request id, e há rate
> limiting nas rotas sensíveis. Paginação existe nas listas grandes, mas frota e usuários ainda não têm. A
> concorrência otimista detecta conflito, mas só a frota manda a versão do cliente. E não temos idempotência:
> se a rede falhar e o app reenviar o registro, nasce uma ocorrência duplicada. Isso entra no RP5. Agora o
> Gustavo leva o sistema para a nuvem."

---

## Bloco 5 · Gustavo Anjos (slides 18–21, 3 min 30 s)

**Slide 18, comparação (60 s)**
> "Comparamos seis provedores. Os requisitos que pesaram: dados policiais preferencialmente no Brasil, WebSocket
> de longa duração, PostgreSQL gerenciado e armazenamento de objetos imutável. AWS, Google e Azure têm região no
> Brasil e ficam entre 40 e 70 dólares por mês no piloto. DigitalOcean e Hetzner são mais baratos, mas não têm
> região aqui, e na Hetzner teríamos de administrar o banco. A Vercel serve só para o frontend, porque limita a
> conexão WebSocket à duração da função."

**Slide 19, escolha (50 s)**
> "Escolhemos AWS em São Paulo, mesmo não sendo a mais barata. Primeiro pelos dados no Brasil. Depois porque os
> serviços casam com o que já temos: RDS é o mesmo PostgreSQL, S3 com Object Lock guarda evidências sem permitir
> alteração, como a nossa cadeia de custódia, e o balanceador suporta WebSocket com certificado gratuito. O piloto
> com uma réplica fica perto de 50 dólares por mês; a produção com alta disponibilidade, perto de 150."

**Slide 20, topologia (55 s)**
> "Esta é a topologia para o tech lead. Web, app e terminal entram pelo Route 53 e pelo CloudFront, que também
> entrega o frontend estático do S3. A API roda no ECS Fargate atrás de um balanceador com HTTPS e WebSocket. O
> banco fica numa sub-rede privada, sem acesso da internet, e os segredos no Secrets Manager. Em amarelo está o
> que o RP5 acrescenta: Redis para o publicador e o limitador, que é o que permite mais de uma réplica, e um
> worker separado para o simulador e as tarefas agendadas."

**Slide 21, implantação (45 s)**
> "Sobre estratégias de implantação: hoje, com uma réplica, fazemos recreate, e a troca derruba o WebSocket por
> alguns segundos; web e app reconectam sozinhos. Com Redis passamos para blue/green, com o ambiente antigo de
> prontidão para rollback, e canary nas mudanças de risco. As migrações seguem o padrão expand/contract, e o CI já
> testa subir e descer cada uma. O Fade agora mostra o sistema funcionando."

### ▶ Inserção B: o sistema funcionando (slide 22, ~6 min)

Gravação do Fade: web no navegador do Windows e celular espelhado com scrcpy, lado a lado no OBS. Voz por cima
(ao vivo ou narrada depois). O checklist técnico e os planos B estão em `ROTEIRO_VIDEO_MOBILE.md` (pasta `sgopi/`).

**Preparar antes:** banco, backend e web no ar; `adb reverse tcp:8000 tcp:8000`; simulador ligado no Painel tático
(web, como `operador`); uma ocorrência **B** já validada com vítima e suspeito para o Cartório. Senha de todos:
`Senha@123`.

| Tempo | Tela | O que acontece | Falar (resumo) |
|---|---|---|---|
| 0:00–1:00 | App, `agente` | Registrar ocorrência com local no mapa, um envolvido e uma foto | "O agente registra em campo pelo celular; a foto vira evidência com hash." |
| 1:00–1:45 | Web, `delegado` | Fila do Delegado → abrir a ocorrência nova → Validar | "O delegado valida no web; o sistema calcula o hash da narrativa." |
| 1:45–3:30 | Web `operador` + app `operador` | No app, painel ao vivo; no web, despachar a ocorrência para a viatura sugerida; no app a viatura fica azul com a rota; aviso de chegada | "Despacho pelo web e o celular atualiza na hora pelo mesmo WebSocket." |
| 3:30–4:00 | App, `operador` | Encerrar o atendimento com desfecho; mostrar o web ficando verde | "O caminho inverso também funciona." |
| 4:00–5:15 | App, `delegado` | Cartório: instaurar inquérito com a ocorrência B e concluir; conceder medida protetiva e renovar | "Os extras de cartório também estão no app, com as mesmas regras do backend." |
| 5:15–5:45 | App | (Opcional) Terminal da viatura enviando posição | "O celular pode virar o terminal embarcado da viatura." |
| 5:45–6:00 | Web | Trilha de auditoria filtrada pela ocorrência | "E cada passo ficou registrado na auditoria." |

---

## Bloco 6 · Fade Kanaan (slides 23–24, 2 min)

**Slide 23, ajustes e roadmap (85 s)**
> "Antes de gravar, revisamos o sistema com o material do professor e fizemos quatro ajustes: a falha de acesso
> na ciência de alerta, a validação do hash do laudo, o código próprio para erro de regra de negócio e os
> cabeçalhos de segurança. Todos com teste. Para o RP5, a manutenção evolutiva começa por tirar o sistema do
> localhost: Dockerfile e implantação na AWS. Depois, evidências no S3, Redis para poder ter mais de uma réplica,
> refresh token com revogação e MFA, idempotência no registro e no despacho, e as dívidas que a nossa própria
> revisão crítica registrou."

**Slide 24, encerramento (35 s)**
> "A principal lição do RP4 foi que a arquitetura hexagonal empurrou as decisões de nuvem para os adaptadores. O
> núcleo que testamos aqui é o mesmo que vai para a AWS no RP5; muda só o que está em volta. O código e esta
> análise completa estão no repositório. Obrigado."

---

## Gravação e edição

**Gravação dos slides**
- Cada membro grava o próprio bloco (OBS, tela inteira do navegador em `F`, saída 1920×1080, 30 fps), com
  microfone de fone de ouvido em lugar silencioso. Webcam é opcional; se usar, coloque no canto superior direito
  (o canto inferior direito tem o número do slide).
- Os slides são um palco fixo de 1920×1080 (16:9) que escala para a tela. Em monitor QHD (2560×1440) ou 4K,
  que também são 16:9, a tela cheia fica idêntica e nítida: no OBS deixe a resolução base igual à do monitor e a
  resolução de saída em 1920×1080. Em monitor 16:10 ou ultrawide aparecem faixas cinzas nas bordas; nesse caso,
  recorte a captura no OBS ou grave a janela do navegador em 1920×1080.
- Fonte: os slides usam Inter (Google Fonts) e precisam de internet para carregá-la; sem rede caem na fonte do
  sistema, sem quebrar o layout.
- Abrir direto no seu primeiro slide: `index.html#6` (Mateus), `#10` (Matheus), `#14` (Gabriel), `#18`
  (Gustavo), `#23` (Fade). Esperar 1 s antes de falar, para a animação terminar.
- Gravar em blocos curtos; errou, volta um slide e repete. Na edição se corta.

**Montagem (ordem da timeline)**
1. Rodrigo → Mateus → Matheus.
2. Slide 13 por 2 s, depois a **Inserção A**.
3. Gabriel → Gustavo.
4. Slide 22 por 2 s, depois a **Inserção B**.
5. Fade (23–24).

**Edição**
- Cortar silêncios longos e esperas de terminal (pytest, build).
- Na Inserção B, acelerar 2× os trechos de digitação e a viatura andando até o local.
- Os slides não mostram quem fala: na edição, entra uma legenda com o nome (ex.: "Gabriel Ortiz · autenticação
  e autorização") nos primeiros segundos de cada bloco e de cada inserção.
- Conferir a duração final: até 30 min.
