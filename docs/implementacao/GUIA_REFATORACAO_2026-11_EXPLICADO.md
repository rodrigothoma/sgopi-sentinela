# Guia explicado da refatoração — SGOPI Sentinela (novembro/2026)

> **Para quem é este documento:** para quem quer entender o que foi feito na refatoração de novembro de 2026 **sem precisar conhecer padrões de projeto**. Cada termo técnico é explicado na primeira vez que aparece, quase sempre com uma comparação do dia a dia.
>
> **Documento de origem:** [`PLANO_REFATORACAO_2026-11.md`](PLANO_REFATORACAO_2026-11.md). O plano é o registro técnico, com os commits e as caixas de seleção. Este guia é a versão comentada dele: **o que** foi feito, **por que**, **o que melhorou** e **o que ainda falta**.
>
> **Situação em 09/11/2026:** Ondas 0, 1 e 2 concluídas. Ondas 3, 4 e 5 pendentes (com alguns itens adiantados).

---

## Sumário

1. [Antes de começar: o vocabulário mínimo](#1-antes-de-começar-o-vocabulário-mínimo)
2. [O que é uma refatoração e por que fazer uma](#2-o-que-é-uma-refatoração-e-por-que-fazer-uma)
3. [Como o trabalho foi organizado (ondas e níveis de risco)](#3-como-o-trabalho-foi-organizado-ondas-e-níveis-de-risco)
4. [O antes e o depois em números](#4-o-antes-e-o-depois-em-números)
5. [Onda 0 — Bugs e segurança](#5-onda-0--bugs-e-segurança)
6. [Onda 1 — Fundações do domínio](#6-onda-1--fundações-do-domínio)
7. [Onda 2 — Camada de aplicação](#7-onda-2--camada-de-aplicação)
8. [Mudanças que o usuário ou o time percebem](#8-mudanças-que-o-usuário-ou-o-time-percebem)
9. [Como sabemos que nada quebrou (a rede de proteção)](#9-como-sabemos-que-nada-quebrou-a-rede-de-proteção)
10. [Próximos passos (Ondas 3, 4 e 5)](#10-próximos-passos-ondas-3-4-e-5)
11. [Glossário rápido](#11-glossário-rápido)

---

## 1. Antes de começar: o vocabulário mínimo

O backend do SGOPI Sentinela é organizado em **camadas**, como um prédio em que cada andar tem uma função e só conversa com os andares permitidos. Esse modelo se chama **arquitetura hexagonal** (ou *Ports & Adapters*, "portas e adaptadores").

Pense numa delegacia:

| Camada (pasta) | Analogia | O que guarda |
| :--- | :--- | :--- |
| `domain/` (**domínio**) | O Código Penal e o regulamento interno | As **regras do negócio policial**: o que é uma ocorrência, quando ela pode ser validada, quanto tempo dura uma medida protetiva. Não sabe nada de internet, banco de dados ou telas. |
| `application/use_cases/` (**casos de uso**) | O procedimento passo a passo de cada atendimento | A **sequência de ações** de cada funcionalidade: "para validar uma ocorrência, confira a permissão, busque a ocorrência, aplique a regra, salve, registre na auditoria". |
| `application/ports/` (**portas**) | Os formulários e protocolos padronizados | **Contratos**: descrevem *o que* precisa ser feito ("salve esta ocorrência") sem dizer *como*. |
| `adapters/` (**adaptadores**) | Os funcionários e equipamentos que executam | A **tecnologia de verdade**: o site/API (FastAPI), o banco de dados (PostgreSQL), o WebSocket do mapa em tempo real. |
| `infrastructure/` | A administração do prédio | **Configuração e montagem**: liga cada contrato ao seu executor (`di.py`), configura o banco, os logs, os idiomas. |

A regra de ouro: **as regras do negócio não dependem da tecnologia**. Se amanhã o banco de dados mudar, o Código Penal (domínio) não muda. Isso é verificado automaticamente por uma ferramenta chamada `import-linter`, que reprova o código se uma camada "entrar no andar errado".

Outros termos que aparecem o tempo todo:

- **Entidade / agregado**: um "objeto" importante do negócio com identidade própria — uma Ocorrência, uma Viatura, um Inquérito, uma Medida Protetiva.
- **DTO** (*Data Transfer Object*, "objeto de transferência de dados"): um envelope simples com campos bem definidos, usado para levar dados de uma camada para outra. É como um formulário padronizado: todo mundo sabe quais campos existem.
- **Padrão de projeto** (*design pattern*): uma **solução conhecida e com nome** para um problema que se repete em software. Assim como na engenharia civil existe "viga", "pilar" e "laje", em software existem "Strategy", "Template Method" etc. Usar o nome certo permite que qualquer desenvolvedor reconheça a solução rapidamente.
- **Teste automatizado**: um pequeno programa que verifica se outro programa se comporta como esperado. O projeto tem mais de mil deles.

---

## 2. O que é uma refatoração e por que fazer uma

**Refatorar é reorganizar o código sem mudar o que ele faz para o usuário.** É como reformar a parte elétrica de uma casa: as tomadas continuam no mesmo lugar e funcionando, mas os fios por dentro ficam organizados, identificados e seguros.

### Por que o SGOPI precisava disso?

Em 06/11/2026 uma análise do código encontrou problemas típicos de um sistema que cresceu rápido:

1. **Regras repetidas em muitos lugares.** A regra "quem pode consultar inquéritos" estava escrita em mais de 20 lugares, e nem sempre igual. Quando lugares diferentes discordam, aparecem falhas de segurança (e apareceram — ver Onda 0).
2. **Arquivos enormes.** Um único caso de uso (busca de conexões entre ocorrências) tinha 421 linhas e 29 números "mágicos" (valores soltos sem nome, como `1200` ou `20`, que ninguém sabia de onde vinham).
3. **Código copiado e colado.** O mesmo trecho de "aumentar a versão do registro" estava copiado 12 vezes; a mesma validação de "texto não pode ser vazio" estava em 28 lugares.
4. **Contratos frouxos.** Algumas partes trocavam dados como "dicionários" genéricos (um saco de chaves e valores sem formato garantido), o que deixa erros passarem despercebidos.

### O que se ganha com a refatoração

- **Menos bugs**: uma regra escrita em um só lugar não tem como divergir de si mesma.
- **Mudanças mais baratas**: alterar uma permissão passa a ser editar uma linha, não caçar 20 arquivos.
- **Código mais fácil de ler** para quem chega na equipe (inclusive agentes de IA).
- **Mais segurança para evoluir**: com testes e estrutura clara, dá para adicionar funcionalidades sem medo de quebrar outras.

---

## 3. Como o trabalho foi organizado (ondas e níveis de risco)

### 3.1 Ondas

O trabalho foi dividido em **ondas**, do mais urgente/fundamental para o mais periférico — como reformar primeiro a fundação, depois as paredes, depois o acabamento:

| Onda | Tema | Situação |
| :--- | :--- | :--- |
| 0 | Bugs e segurança | ✅ Concluída |
| 1 | Fundações do domínio (regras de negócio) | ✅ Concluída |
| 2 | Camada de aplicação (casos de uso) | ✅ Concluída (na branch `matheus-Fastapi`, ainda não integrada na `dev`) |
| 3 | Adaptadores e infraestrutura (banco, API, montagem) | ⏳ Pendente (2 itens adiantados) |
| 4 | Frontend (telas) | ⏳ Pendente |
| 5 | Testes e documentação | ⏳ Parcial |

### 3.2 Níveis de impacto (🔴 🟠 🟢)

Cada mudança recebeu um "semáforo" que mede **o quanto ela pode quebrar** — não o quanto ela vale:

| Nível | Quando se aplica | O que se exige antes de aceitar |
| :--- | :--- | :--- |
| 🔴 **Alto** | Atravessa várias camadas, mexe no banco, na montagem do sistema, no tempo real ou em algo que o usuário vê | Testes que "fotografam" o comportamento antes de mexer, verificação completa **e** o teste de ponta a ponta no navegador verde; revisão de duas pessoas; um PR só para essa mudança |
| 🟠 **Médio** | Fica numa camada, mas mexe em 3 a 10 arquivos | Testes da camada sem alterar o que eles esperam; verificação rápida; revisão de uma pessoa |
| 🟢 **Baixo** | Local e mecânico (dar nome a um número, extrair uma função pequena) | Testes existentes; verificação rápida; revisão simples |

**Por que isso importa:** em vez de tratar toda mudança com o mesmo cuidado (o que seria lento) ou com o mesmo descuido (o que seria perigoso), o cuidado é proporcional ao risco. Na Onda 2 isso se confirmou: só os itens 🔴 precisaram de testes novos de proteção e trouxeram mudanças de comportamento a comunicar.

Regras derivadas:

- Itens 🔴 entram **um de cada vez**.
- Itens 🔴 que tocam registro, validação ou despacho de ocorrências precisam da jornada completa no navegador funcionando antes e depois.
- Itens 🟢 podem ser feitos por qualquer pessoa como "aquecimento".

---

## 4. O antes e o depois em números

| O que foi medido | Antes (06/11) | Depois da Onda 2 (08/11) | O que significa |
| :--- | :--- | :--- | :--- |
| Checagens de permissão escritas à mão (`if ator.papel ...`) | 15 | **0** | Toda permissão vem de um catálogo único |
| Listas de papéis duplicadas | 20+ | **0** | Não há mais como duas partes discordarem sobre quem pode o quê |
| Textos soltos de auditoria | 39 | **0** | Toda operação auditada tem nome padronizado |
| Incrementos manuais de versão (`versao += 1`) | 12 | **0** | Uma única peça cuida disso |
| Validações de texto repetidas | 28 | **0** | Uma única função valida textos obrigatórios |
| Testes automatizados do backend | 831 | **1068** | +237 testes |
| Cobertura de testes nas regras de negócio | 95,4% | **98%** | Quase todo o código de regras é exercitado por testes |
| Funções longas (> 35 linhas) na aplicação | 20 | **5** | Código em pedaços menores e legíveis |
| Casos de uso que importam outros casos de uso | 16 | **0** | Cada funcionalidade é independente |
| "Portas" para gerar números de protocolo | 6 | **1** | Um gerador único para todo tipo de numeração |
| Caso de uso do motor de conexões | 421 linhas, 29 constantes | **113 linhas** | A lógica foi para o lugar certo (domínio) |
| Testes no navegador (Cypress) | 36 | **39** | Inclui a jornada completa cidadão → delegada → operador |

Ainda **não** mudaram (são alvo das próximas ondas): o tamanho do arquivo de montagem `di.py` (1117 linhas), a maior tela do frontend (`InqueritosPage.tsx`, 1362 linhas) e 8 repositórios sem "tradutor" (Mapper).

---

## 5. Onda 0 — Bugs e segurança

Antes de reorganizar, era preciso **apagar os incêndios**. A Onda 0 corrigiu falhas reais, várias delas de segurança. Aqui não há padrão de projeto: são correções.

| Problema | O que acontecia | O que foi feito | Por que importa |
| :--- | :--- | :--- | :--- |
| **Sigilo de ofícios não era verificado** | Qualquer usuário com acesso à tela de ofícios via ofícios confidenciais | A consulta agora considera o papel do usuário e o nível de sigilo; ofício sem acesso responde "não encontrado" (404) | Informação sigilosa de investigação vazava internamente |
| **Sigilo vazava por notificações e tempo real** | Mesmo corrigida a tela, o assunto do ofício chegava como notificação e pelo WebSocket a quem não podia ver | Notificações e eventos de tempo real passaram a respeitar o sigilo | Mesmo vazamento, por outro caminho (encontrado durante a correção do anterior) |
| **Frontend enviava `RESTRITO`** | Esse valor não existia no backend; todo ofício marcado "Restrito" era gravado como **público** | O frontend passou a enviar `RESERVADO`, o valor correto | Ofícios que deviam ser protegidos ficavam abertos |
| **Data errada nas medidas protetivas** | O sistema usava o horário UTC (Londres); entre 21h e 24h no Brasil, a data "pulava" para o dia seguinte | Passou a usar a data operacional local | Prazos de medidas protetivas são legais; um dia de erro é grave |
| **Listagem de ofícios perdia registros** | O filtro por departamento era aplicado **depois** de cortar a lista (paginação), então registros sumiam | O filtro foi para o banco de dados, antes do corte | Usuários não viam ofícios que existiam |
| **Corrida na numeração de ofícios** | Dois ofícios enviados ao mesmo tempo podiam receber o mesmo número | Trocada por uma operação atômica do banco (UPSERT), igual às outras numerações | Números de protocolo precisam ser únicos |
| **Permissão de inquéritos divergente** | Tela, API e regra de negócio discordavam sobre quem podia consultar inquéritos | Regra única: Delegado, Supervisor e Operador Central | Divergência = brecha ou bloqueio indevido |
| **Falha silenciosa** | Um erro era "engolido" (`except Exception: return []`) e o sistema fingia que estava tudo bem | O erro passou a ser registrado em log | Erros escondidos são impossíveis de investigar |
| **Testes com "dublês" desonestos** | As peças falsas usadas nos testes (*fakes*) não se comportavam como o banco real no controle de versão | Os fakes foram corrigidos e uma bateria de "testes de contrato" roda os mesmos testes contra o fake e contra o banco real | Testes que passam com um fake errado dão falsa segurança |
| **Biblioteca com alerta de segurança** | Uma dependência do frontend (`follow-redirects`) tinha vulnerabilidade de severidade alta | Atualizada | Higiene básica de segurança |

**O que melhorou:** o sistema ficou mais seguro (sigilo realmente respeitado), mais correto (datas, numeração, listagens) e os testes ficaram mais confiáveis.

---

## 6. Onda 1 — Fundações do domínio

Com os incêndios apagados, a Onda 1 criou **peças reutilizáveis** na camada de regras de negócio. A ideia é: em vez de cada funcionalidade reinventar a mesma regra, todas usam a mesma peça.

### 6.1 Catálogo de permissões — padrão **Policy** (🔴 Alto)

**O problema:** "quem pode fazer o quê" estava espalhado. Em um lugar, `if ator.papel != DELEGADO`; em outro, uma lista `(DELEGADO, SUPERVISOR)`; num terceiro, uma lista um pouco diferente. Foram 15 checagens à mão e mais de 20 listas duplicadas.

**O que é o padrão Policy (Política):** concentrar as regras de autorização numa "tabela de políticas" consultada por todos. É como o quadro de acesso na portaria de um prédio: em vez de cada porta ter sua própria lista de quem entra, todas as portas consultam o mesmo quadro.

**O que foi feito:** criado `domain/usuario/permissoes.py`, com:

- uma lista de **permissões** com nome (`CONSULTAR_INQUERITOS`, `DESPACHAR_VIATURA`, `GERIR_MEDIDAS`, ...);
- uma **tabela** que diz quais papéis têm cada permissão. Exemplo real:

```python
Permissao.CONSULTAR_INQUERITOS: frozenset({DELEGADO, SUPERVISOR, OPERADOR_CENTRAL}),
Permissao.GERIR_MEDIDAS:        frozenset({DELEGADO}),
```

- nos casos de uso, uma única forma de checar: `ator.exigir(Permissao.X, ...)`;
- nas rotas da API e no WebSocket, `exigir_permissao(Permissao.X)`.

**Por que foi feito:** foi justamente a divergência entre camadas que causou o bug de inquéritos e parte do vazamento de sigilo da Onda 0.

**O que melhora:**
- Mudar uma permissão = mudar **uma linha**.
- É impossível a tela, a API e a regra discordarem, porque todas leem a mesma tabela.
- Auditores e gestores podem ler a tabela e entender o controle de acesso do sistema inteiro.

### 6.2 Catálogo de auditoria — padrão **Catálogo de Enum** (🟠 Médio)

**O problema:** cada registro de auditoria ("quem fez o quê, quando") era gravado com um texto digitado à mão, como `"ENVIO_COMUNICACAO_INTERAGENCIAS"`. Eram 39 textos soltos. Um erro de digitação gerava uma operação "nova" que ninguém encontraria num filtro.

**O que é um Enum:** uma lista fechada de valores com nome. Em vez de digitar o texto, o programador escolhe da lista — como um campo de seleção num formulário, em vez de um campo de texto livre.

**O que foi feito:** `domain/auditoria/catalogo.py` com `OperacaoAuditada` (ex.: `interagencias.enviar`) e `EntidadeAuditada`. Para não perder os registros antigos (que têm a grafia velha e **não podem ser alterados**, pois a auditoria é imutável), foi criada a função `grafias()`, que reconhece os dois formatos na leitura.

**O que melhora:** fim dos erros de digitação na auditoria; um padrão de nomes único (`dominio.acao`); filtros da trilha de auditoria confiáveis.

### 6.3 Máquina de estados — padrão **State Machine** (🔴 Alto)

**O problema:** uma ocorrência passa por estados (`AGUARDANDO_REVISAO` → `VALIDADA` → `EM_ATENDIMENTO` → `ENCERRADA`, entre outros). As regras de "de qual estado posso ir para qual" estavam espalhadas em vários `if status not in (...)` dentro de métodos diferentes.

**O que é uma máquina de estados:** uma **tabela de transições permitidas**. Pense num semáforo: do verde só se vai para o amarelo; do amarelo só para o vermelho. Não existe "do verde direto para o vermelho". Em vez de escrever essas regras em vários lugares, escreve-se a tabela uma vez.

**O que foi feito:** `domain/shared/maquina_estados.py`, uma máquina genérica, e cada agregado (Ocorrência, Viatura, Inquérito, Medida Protetiva) declara sua tabela. Trecho real da ocorrência:

```python
(AGUARDANDO_REVISAO, VALIDAR)               -> VALIDADA
(AGUARDANDO_REVISAO, DEVOLVER_PARA_CORRECAO) -> EM_CORRECAO
(AGUARDANDO_REVISAO, REJEITAR)              -> REJEITADA
(EM_CORRECAO,        REENVIAR)              -> AGUARDANDO_REVISAO
(VALIDADA,           DESPACHAR)             -> EM_ATENDIMENTO
(EM_ATENDIMENTO,     ENCERRAR)              -> ENCERRADA
```

**O que melhora:**
- O fluxo de vida de uma ocorrência fica **legível numa tela só**, inclusive para quem não programa.
- Impossível "pular" etapas por descuido (por exemplo, despachar viatura para uma ocorrência que o Delegado ainda não validou — requisito RF04).
- A mesma peça serve para quatro agregados diferentes.

### 6.4 Controle de versão — **Mixin `Versionado`** (🟠 Médio)

**O problema:** o sistema usa **concorrência otimista**: cada registro tem um número de versão. Se dois usuários abrem a mesma ocorrência e ambos salvam, o segundo é avisado de que alguém alterou antes (em vez de apagar sem querer a alteração do primeiro). Para funcionar, toda alteração precisa aumentar a versão — e isso estava copiado 12 vezes (`versao += 1`), com risco de alguém esquecer.

**O que é um Mixin:** um "pacote de comportamento" que pode ser acoplado a várias classes. É como um carimbo padrão que várias seções usam.

**O que foi feito:** `domain/shared/versionado.py` com o método `_tocar(instante)`, que aumenta a versão e registra a hora da alteração. As 5 entidades versionadas usam esse mixin.

**O que melhora:** ninguém mais esquece de atualizar a versão; a regra está num lugar só.

### 6.5 Ajudantes de validação (🟢 Baixo)

- `exigir_texto(...)`: verifica se um texto obrigatório não está vazio ou curto demais (substituiu 28 cópias).
- `interpretar_enum(...)`: converte um valor vindo da tela para a lista fechada correspondente e **recusa** valores inválidos (antes, valores inválidos às vezes viravam silenciosamente o valor padrão).
- Tamanhos mínimos viraram constantes com nome (`TAMANHO_MINIMO_...`) em vez de números soltos.

### 6.6 Regras de volta para as entidades

Algumas regras de negócio estavam nos casos de uso (o "procedimento") em vez de na entidade (o "regulamento"). Foram devolvidas ao lugar certo:

- `Ocorrencia.exigir_vinculavel()` — se a ocorrência pode ser vinculada a um inquérito;
- `Ocorrencia.exigir_despachavel()` — se pode receber viatura;
- `MedidaProtetiva.precisa_alerta()` — se a medida está perto de vencer.

**Por que:** a regra fica junto dos dados que ela protege, e qualquer funcionalidade que use a entidade herda a regra automaticamente.

### 6.7 Hash da narrativa — padrão **Strategy** (🟢 Baixo)

Toda ocorrência validada tem um **hash SHA-256** da narrativa: uma "impressão digital" do texto que muda se qualquer letra mudar, provando que o documento não foi adulterado. A forma de preparar o texto antes de calcular o hash (canonicalização) foi extraída para `domain/ocorrencia/hash_narrativa.py`, com **uma estratégia por versão**.

**O que é o padrão Strategy (Estratégia):** ter várias formas intercambiáveis de fazer a mesma coisa, cada uma numa peça separada, e escolher qual usar. Como ter várias receitas de bolo numeradas: um documento antigo diz "fui feito com a receita 1" e o sistema usa a receita 1 para conferir.

**O que melhora:** hashes antigos continuam verificáveis mesmo que a forma de calcular mude no futuro, e a entidade `Ocorrencia` ficou menor.

### 6.8 Enums e constantes (parcial)

Foi criada uma escala única de prioridade (`domain/shared/prioridade.Prioridade`), reaproveitado o cálculo de distância (Haversine), e prazos ganharam nomes. **Ficou pendente** tipar com lista fechada os campos `departamento_origem` e `papel_destinatario`, porque isso mexe no banco de dados — foi para a Onda 3.

---

## 7. Onda 2 — Camada de aplicação

A Onda 2 reorganizou os **casos de uso** (os "procedimentos"). Foi executada do menor para o maior risco (🟢 → 🟠 → 🔴), **um commit por passo**, com todos os testes verdes a cada passo.

Antes de mexer em trechos sem testes suficientes, foram escritos **testes de caracterização**: testes que "fotografam" o comportamento atual exatamente como ele é (qual auditoria é gravada, qual mensagem de erro aparece, qual resposta sai). Eles passam antes da mudança e precisam continuar passando depois. É como fotografar a fiação antes de desmontar o quadro de luz.

### 7.1 🟢 Constantes únicas em `domain/shared` — padrão **Value Object**

**O problema:** o número `1000` (metros por quilômetro) aparecia repetido em quatro lugares (simulador, motor de conexões, áreas de risco, registro de posição). O tamanho de um hash SHA-256 (`64` caracteres) estava fixo em dois lugares.

**O que foi feito:**
- `METROS_POR_KM` e `Coordenada.distancia_metros()` em `domain/shared/geo.py`. Uma **Coordenada** (latitude + longitude) virou um *Value Object*: um objeto pequeno, definido só pelo seu valor, que sabe calcular a própria distância até outra coordenada.
- `TAMANHO_HASH_SHA256` e `eh_hash_sha256()` em `domain/shared/integridade.py`.
- `LIMITE_VARREDURA` (500) no alerta de vencimento de medidas.

**O que melhora:** um único cálculo de distância no sistema inteiro — e isso importa porque a distância define **qual viatura é sugerida primeiro** no despacho (RF02).

### 7.2 🟢 `obter_ou_falhar` — função genérica de busca

**O problema:** 14 lugares repetiam "busque o registro; se não existir, devolva erro 404 com tal mensagem". Além disso, havia **16 casos de uso importando outros casos de uso** só para reaproveitar essas pequenas funções, criando um emaranhado de dependências.

**O que foi feito:** a função `obter_ou_falhar(busca, id, mensagem, chave)` em `application/use_cases/_comum.py`, atalhos como `carregar_ocorrencia` e `carregar_viatura`, e arquivos `_comum.py` por pacote. Resultado: **nenhum caso de uso importa outro**.

**O que melhora:** cada funcionalidade pode ser entendida e alterada isoladamente; mensagens de "não encontrado" ficam padronizadas e traduzíveis (pt/en).

### 7.3 🟢 Mapeadores por pacote — padrão **Data Mapper**

**O problema:** o código que monta a "resposta" de um laudo, medida ou inquérito (transformar a entidade num DTO de saída) estava repetido em vários casos de uso.

**O que é um Data Mapper:** uma peça cuja única função é **traduzir** um formato em outro. Como um tradutor juramentado: recebe o documento num idioma e entrega no outro, sempre do mesmo jeito.

**O que foi feito:** arquivos `_mapeadores.py` por pacote, para `LaudoOutput`, `MedidaProtetivaOutput`, `InqueritoOutput` e o resumo de ocorrências de um inquérito (este último substituiu um laço repetido em 4 casos de uso).

**O que melhora:** se um campo novo for adicionado à resposta, muda-se um lugar só. Um efeito colateral positivo: descobriu-se que renovar/revogar medida devolvia sempre `null` num campo — agora devolve o valor certo.

### 7.4 🟠 Áreas de risco — **Domain Service** + **Parameter Object**

**O problema:** o cálculo das "manchas criminais" (regiões com muitas ocorrências próximas, que alimentam o mapa de calor e o banner de criticidade) estava dentro do caso de uso, com números soltos: raio de 1200 m, mínimo de 2 ocorrências em 24 h ou 3 em 7 dias, raio entre 350 e 1500 m, folga de 150 m, nível crítico com 3 ou mais, limite de 500.

**O que é um Domain Service (Serviço de Domínio):** uma regra de negócio que não pertence a uma única entidade (envolve muitas ocorrências ao mesmo tempo). Ela fica no domínio, como uma "norma" que opera sobre vários registros.

**O que é um Parameter Object (Objeto de Parâmetros):** agrupar números que são ajustados **em conjunto** numa única ficha com nome. Em vez de 8 números soltos, existe `ParametrosAreasRisco`, com valores padrão, que pode ser trocada inteira (por exemplo, para testar outra calibragem).

**O que foi feito:** `domain/inteligencia/manchas.py` (com `identificar_areas_risco`, `AreaRisco` e `NivelRisco`) e `ParametrosAreasRisco`. O caso de uso agora só lê os dados, chama o serviço e devolve a resposta.

**O que melhora:** a calibragem do mapa de calor fica explícita e documentada; a regra é testável sem banco de dados; o caso de uso ficou curto.

### 7.5 🟠 Motor de conexões — **Strategy** + **Parameter Object**

Este é o item mais visível da Onda 2.

**Contexto:** o *motor de conexões* sugere ao Delegado ocorrências que podem estar relacionadas a um inquérito: mesmo suspeito, mesma natureza do crime, mesmo artigo do Código Penal, mesmo objeto apreendido (placa, número de série), mesma área de risco, proximidade geográfica e proximidade no tempo. Cada critério soma pontos.

**O problema:** tudo isso estava num único arquivo de caso de uso com **421 linhas e 29 constantes** (pesos, limiares, raios, janelas de tempo). Para entender ou ajustar um critério, era preciso ler o arquivo inteiro.

**O que foi feito:**

1. **Strategy:** cada critério virou uma peça separada em `domain/inquerito/motor_conexoes.py`:
   - `CriterioEnvolvidos` (mesma pessoa, por documento ou nome),
   - `CriterioNatureza` (mesmo tipo de crime ou "família" de crimes),
   - `CriterioTipificacao` (mesmos artigos penais),
   - `CriterioItensApreendidos` (mesmas placas ou números de série),
   - `CriterioAreaRisco` (ambas dentro da mesma mancha criminal),
   - `CriterioProximidade` (perto no mapa),
   - `CriterioCorrelacaoTemporal` (perto no tempo).

   O `MotorConexoes` aplica todos em ordem e soma os pontos. É como uma banca de avaliadores: cada um avalia um aspecto e dá sua nota; o motor soma.

2. **Parameter Object:** as 29 constantes viraram `ParametrosMotorConexoes`.

3. **Famílias criminais revisadas:** cada natureza de crime passou a pertencer a no máximo **uma** família (antes, uma natureza podia cair em duas e pontuar errado). Crimes culposos (sem intenção) ficaram sem família.

4. **Motivos estruturados:** antes, o motivo de uma conexão era só um texto ("mesmo suspeito"). Agora cada motivo tem `tipo`, `pontos`, `params` e `texto` (`MotivoConexao`). A API passou a devolver `motivos_detalhados` **além** do antigo `motivos`, para não quebrar o frontend atual.

5. **Tipagem:** as áreas de risco passaram a trafegar como objetos com formato definido (`AreaRiscoOutput`, `AreaRiscoReferencia`) em vez de dicionários genéricos.

**Resultado:** o caso de uso caiu de **421 para 113 linhas**.

**O que melhora:**
- Para adicionar um novo critério (por exemplo, "mesmo modus operandi"), cria-se uma peça nova **sem mexer nas existentes** (princípio aberto/fechado).
- Cada critério é testado isoladamente.
- O frontend poderá, no futuro, mostrar ícones por tipo de motivo (ver Onda 4) em vez de procurar palavras no texto.

### 7.6 🟠 Portas mais enxutas — padrão **Factory/Enum de prefixos**

**O problema:** havia **6 portas** diferentes para gerar números sequenciais (protocolo de ocorrência, número de ofício, de inquérito etc.), todas praticamente iguais. Também havia métodos declarados nos contratos que **ninguém chamava** e nomes inconsistentes para a mesma ação.

**O que foi feito:**
- Uma única porta `GeradorNumeroSequencial.proximo(tipo, ano)`, com uma lista fechada `TipoNumeracao` dizendo qual numeração se quer. A implementação no banco (`GeradorNumeroSequencialSQLAlchemy`) escolhe a tabela pelo tipo. Isso **adiantou um item da Onda 3**.
- Removidos 4 métodos abstratos sem uso e um DTO duplicado (`UsuarioOutput`).
- Nomes padronizados: `buscar_por_id` e `input_dto` em todo lugar.

**O que melhora:** menos código para manter (princípio de segregação de interfaces: contratos pequenos e com o que é realmente usado); adicionar um novo tipo de numeração é adicionar um item à lista.

### 7.7 🔴 `ComandoAuditado` — padrão **Template Method**

Este é o item de maior impacto da Onda 2.

**O problema:** muitos comandos do sistema seguem **exatamente a mesma sequência**: validar ocorrência, devolver para correção, rejeitar, arquivar, excluir, renovar medida, revogar medida, concluir inquérito, anexar laudo, alterar papel de usuário, desativar e reativar usuário. Cada um repetia a sequência à mão — e a **ordem importa**: se a auditoria for gravada depois da confirmação no banco e algo falhar no meio, uma alteração pode ficar **sem registro de auditoria**, o que viola o requisito de imutabilidade e rastreabilidade (RNF03).

**O que é o padrão Template Method (Método Modelo):** escrever a sequência fixa **uma única vez** numa "classe modelo", deixando lacunas para as partes que variam. É como um formulário oficial pré-impresso: a estrutura é sempre a mesma, e cada caso preenche só os campos em branco.

**O que foi feito:** `application/use_cases/_base.py` com a classe `ComandoAuditado`. A sequência fixa é:

```
1. autorizar            (o usuário tem permissão?)
   ── início da transação ──────────────────────────────
2. carregar             (buscar o registro)
3. estado anterior      (fotografar como estava, para a auditoria)
4. aplicar              (executar a regra de negócio)
5. salvar
6. auditar              (gravar quem, quando, antes e depois)
7. efeitos colaterais   (ex.: notificar o autor)
   ── confirmar (commit) ───────────────────────────────
8. publicar eventos     (avisar o mapa/telas em tempo real)
9. montar a resposta
```

Cada comando concreto preenche só as lacunas (o que é "aplicar" para validar uma ocorrência é diferente do que é para revogar uma medida).

**Ponto-chave:** os passos 2 a 7 estão **dentro de uma transação**. Transação é um "tudo ou nada": ou todos os passos são confirmados juntos, ou nenhum é. Se a regra de negócio falhar, nada é salvo, nada é auditado e nada é anunciado. E os eventos de tempo real só saem **depois** da confirmação, então o painel nunca mostra algo que não foi gravado.

**Rede de proteção:** antes de mexer, foram escritos testes de caracterização para renovar, revogar, concluir inquérito e anexar laudo (`23402ba`); só depois o template foi aplicado (`0252e16`).

**O que melhora:**
- **Garantia de auditoria**: é impossível um comando desses alterar dados sem deixar rastro.
- **Ordem correta sempre**: ninguém mais pode inverter "auditar" e "confirmar" por engano.
- Cada comando ficou pequeno, contendo só o que é específico dele.
- Duas classes-base antigas e parecidas (`_DecisaoBase` e `_GestaoBase`) foram unificadas.

### 7.8 🔴 Notificação, interagências, inteligência e alertas alinhados — **DTO + Unit of Work obrigatória**

**O problema:** quatro áreas do sistema (notificações, comunicação interagências/ofícios, alertas de criticidade e alerta de vencimento de medidas) tinham ficado "fora do padrão":

- trocavam dados como **dicionários genéricos** ou passavam a própria entidade adiante (9 assinaturas assim);
- a **Unidade de Trabalho** era opcional (8 casos com `uow | None`);
- 12 classes tinham o sufixo `UseCase` em inglês, fora da convenção do projeto;
- alguns erros não tinham **chave de tradução**, então a mensagem não podia ser traduzida.

**O que é Unit of Work (Unidade de Trabalho):** a peça que controla a transação "tudo ou nada" descrita acima. Ser **opcional** significava que, em alguns caminhos, as gravações aconteciam sem uma transação explícita — por exemplo, no alerta de vencimento, só o carimbo da medida era confirmado junto, enquanto notificação e auditoria ficavam de fora.

**O que foi feito:**
- UoW **obrigatória** em todos (8 → 0 opcionais).
- **DTOs** de entrada e saída com campos definidos (ex.: `NotificacaoOutput`) no lugar de dicionários.
- Nomes sem `UseCase` (12 → 0).
- `chave` de tradução em todos os erros.
- O alerta de criticidade foi para `inteligencia/alertas_criticidade.py`.
- No alerta de vencimento, o **HTML do e-mail saiu do caso de uso** e foi para um adaptador (`EmailAlertaVencimentoMedida`), atrás de uma nova porta (`PortaEmailAlertaVencimento`). O caso de uso diz "envie o alerta"; o adaptador sabe como montar o e-mail.

**O que melhora:**
- No alerta de vencimento, notificação, auditoria e carimbo agora entram **na mesma transação**, e o evento de tempo real só sai depois da confirmação.
- Dados com formato garantido: um campo faltando é detectado pelo verificador de tipos, não pelo usuário.
- Todas as mensagens de erro podem ser traduzidas.
- O visual do e-mail pode mudar sem tocar na regra de negócio.

### 7.9 🟠 Funções longas quebradas

A regra do projeto é que funções tenham **menos de 35 linhas**. Funções longas foram quebradas em partes menores e com nomes que explicam o que fazem:

| Função | Tamanho antes |
| :--- | :--- |
| `_processar_alerta_medida` | 103 linhas |
| `gerir_comunicacoes.executar` | 85 e 71 linhas |
| `registrar_ocorrencia_policial` | 68 linhas |
| `calcular_areas_risco.executar`, `anexar_laudo`, `instaurar_inquerito`, `solicitar_laudo`, `conceder_medida` | acima de 35 |

**Nenhuma função da lista passa mais de 35 linhas.**

**Por que isso importa:** uma função curta cabe na tela, tem um propósito só e é fácil de testar. Uma função de 100 linhas costuma esconder vários propósitos misturados.

---

## 8. Mudanças que o usuário ou o time percebem

Refatoração em princípio **não muda comportamento**. Mas, ao organizar o código, alguns erros antigos apareceram e foram corrigidos. O time precisa saber:

### Da Onda 1

- **Ofícios sigilosos:** Operador, Escrivão, Agente e Perito não veem mais ofícios `CONFIDENCIAL`; Agente e Perito também não veem `RESERVADO`. Ofício restrito gera uma notificação por papel autorizado.
- **Valores inválidos são recusados:** sigilo, prioridade ou tipo de restrição inválidos agora retornam erro 422 ("dados inválidos"), em vez de o sistema assumir silenciosamente um valor padrão.
- **Nomes de operações na auditoria:** cinco operações mudaram de nome nos registros **novos** (ex.: `ENVIO_COMUNICACAO_INTERAGENCIAS` → `interagencias.enviar`). Os registros antigos continuam com o nome antigo (auditoria não se altera).
- **Ofícios antigos marcados como "Restrito"** pelo bug continuam públicos no banco, porque não há como identificá-los.

### Da Onda 2

- **Conexões entre ocorrências:** "Disparo de arma de fogo" deixou de ser considerado afim de homicídio e lesão corporal (continua afim de porte/posse de arma); "Tentativa de latrocínio" ficou só na família de crimes patrimoniais com violência; crimes culposos só pontuam quando a natureza é idêntica.
- **API de conexões** ganhou o campo `motivos_detalhados` (o campo antigo `motivos` continua igual).
- **Laudo** passou a recusar um "hash" de 64 caracteres que não seja hexadecimal (como a evidência já fazia).
- **Renovar e revogar medida** agora devolvem a data real em `alerta_vencimento_enviado_em` (antes vinha sempre vazio).
- **Auditoria** de ofícios, alertas de criticidade, ciência e alerta de vencimento passou a gravar o **IP** do usuário, como os demais comandos.
- **Alerta de vencimento** passou a gravar tudo numa única transação.
- **Novas mensagens de erro traduzidas** (pt/en): protocolo de ofício não encontrado, alerta não encontrado, medida não encontrada.
- **Removido** um caso de uso que ninguém usava (`CriarNotificacaoUseCase`).

---

## 9. Como sabemos que nada quebrou (a rede de proteção)

Reorganizar dezenas de arquivos sem quebrar nada exige uma rede de proteção em camadas:

| Camada de proteção | O que verifica | Analogia |
| :--- | :--- | :--- |
| **import-linter** | Nenhuma camada "entra no andar errado" (ex.: domínio usando banco de dados) | Inspeção de planta |
| **ruff** | Estilo e erros comuns no Python | Revisão ortográfica |
| **Testes unitários** (1068) | Cada peça isolada faz o que deve | Testar cada tomada |
| **Testes de caracterização** | O comportamento antigo foi preservado | Fotografar a fiação antes de mexer |
| **Testes de contrato** | Os "dublês" de teste se comportam como o banco real | Garantir que o simulador de voo é fiel ao avião |
| **Testes E2E do backend** (13) | Fluxos completos pela API | Ligar o disjuntor geral e ver se tudo acende |
| **Cobertura** (98%) | Quanto do código de regras é exercitado pelos testes | Porcentagem da casa inspecionada |
| **Cypress** (39 testes) | O sistema funciona no navegador, como o usuário usa | Morar na casa por um dia |
| **Jornada completa** (`jornada-completa.cy.ts`) | Cidadão registra → Delegada valida → Operador despacha a viatura mais próxima | O teste de "habite-se" |

A **jornada completa** merece destaque: ela percorre exatamente o escopo do MVP (**RF01 → RF04 → RF02**) no navegador real e é obrigatória antes e depois de qualquer mudança 🔴 que toque registro, validação ou despacho.

Tudo isso roda com um único comando: `./scripts/verificar.sh` (ou `--rapido` para a versão curta).

---

## 10. Próximos passos (Ondas 3, 4 e 5)

### 10.1 Onda 3 — Adaptadores e infraestrutura

Foco: a parte que conversa com o banco de dados, a API e a montagem do sistema.

| Item | Nível | O que é, em linguagem simples | O que vai melhorar |
| :--- | :--- | :--- | :--- |
| **Repositório base versionado** (`RepositorioVersionadoSQLAlchemy`) | 🔴 | 5 repositórios copiam o mesmo código de controle de versão no banco. A ideia é aplicar o mesmo Template Method do `ComandoAuditado`, agora na gravação | Um único lugar garante que "dois usuários salvando ao mesmo tempo" seja sempre detectado |
| **Dividir o `di.py`** (1117 linhas) em `infrastructure/providers/*` | 🔴 | O `di.py` é a "central de montagem" que liga cada contrato ao seu executor. Hoje é um arquivo gigante. A ideia é dividi-lo por assunto, com um `ContextoSessao` no lugar de listas de valores posicionais | Mais fácil achar e alterar a montagem; menos risco de uma peça única (simulador, orquestrador) ser criada duas vezes |
| **Enums em `departamento_origem`/`papel_destinatario`** e nome único do campo de atualização (`atualizado_em` × `atualizada_em`) | 🔴 | Herdado da Onda 1. Exige migração do banco | Fim de valores livres nesses campos; nome consistente |
| **Mappers** para 8 repositórios restantes | 🟠 | Tradutores entre o formato do banco e as entidades, como os já existentes | Conversões de fuso horário e de enums padronizadas |
| **Routers** (schemas, conversores, `Pagina[T]`) | 🟠 (parcial) | Organizar as rotas da API: formatos de resposta num lugar, paginação genérica, regras de negócio fora das rotas | API mais consistente para o frontend |
| **Simulador sem valores duplicados** | 🟠 | Hoje o "passo até o destino" do simulador de viaturas é 300 m num lugar e 35 m em outro | Configuração vinda de um único lugar (`settings.py`) |
| **Performance** | 🟠 | Exportar ocorrências e listar inquéritos sem carregar dados desnecessários | Respostas mais rápidas |
| **Novos contratos do import-linter** | 🟢 | Novas regras automáticas de "quem pode importar quem" | Evita regressões na arquitetura |
| **Segredos como `SecretStr`** | 🟢 | Senhas e chaves num tipo que não aparece em logs | Segurança |

### 10.2 Onda 4 — Frontend (telas)

| Item | Nível | O que é | O que vai melhorar |
| :--- | :--- | :--- | :--- |
| **`<TempoRealProvider>`** | 🔴 | Hoje um delegado pode abrir até 3 conexões de tempo real ao mesmo tempo, e as notificações são buscadas a cada 15 s (*polling*). A ideia é uma única conexão compartilhada por todas as telas (padrões **Provider** e **Observer**: um "rádio central" e várias telas "ouvindo") | Menos carga no servidor, notificações instantâneas |
| **Quebrar páginas gigantes** | 🟠 | `InqueritosPage` (1362 linhas), `MedidasProtetivasPage` (998), `TrilhaAuditoriaPage` (875), `ComunicacaoInteragenciasPage` (816), `PainelTaticoPage` (780) em *hooks* e componentes menores | Telas mais fáceis de manter e testar |
| **Componentes comuns** | 🟢 | Um `<Modal>` único no lugar de 9 cópias, `<SeletorOcorrencia>`, `usePaginacao`, formulários reaproveitáveis | Visual e comportamento consistentes, inclusive acessibilidade |
| **Ícones de conexão por `tipo`** | 🟢 | Usar `motivos_detalhados` (já disponível na API) em vez de procurar a palavra "suspeito" no texto | Fim de um comportamento frágil que quebraria se o texto mudasse |
| **Tipos e serviços centralizados** | 🟠 | Definições de dados num lugar só (ou geradas automaticamente da API) | Frontend e backend sempre em sintonia |
| **i18n e estilos** | 🟢 | Traduzir textos fixos e trocar estilos inline por classes | Sistema totalmente traduzível e visual consistente |
| **Filtro da trilha de auditoria** | 🟢 | Incluir as operações do catálogo que faltam, de preferência vindas da API | Auditoria pesquisável por todas as operações |
| **Testes Cypress** para inquéritos, laudos, medidas e interagências | 🟢 | Mais "testes de morar na casa" | Mais proteção para as próximas mudanças |

### 10.3 Onda 5 — Testes e documentação

- **Traduções faltando (prioridade alta e fácil):** 36 das 147 mensagens de erro do backend não têm tradução; a API devolve a chave crua (por exemplo, `inquerito.apenas_delegado`) em vez da frase. Afeta inquérito, laudo, medida e ocorrência.
- **Testes que faltam:** consultar inquérito, baixar/consultar laudo, linha do tempo, credencial de telemetria e estender os testes de contrato (concorrência otimista) para inquérito, laudo e medida.
- **Higiene da suíte de testes:** calcular o hash de senha uma vez só por execução (acelera os testes), um único ajudante de login, consolidar fakes duplicados em `tests/fakes/`.
- **Documentação:** sincronizar a Wiki, atualizar diagramas (o de sequência `sq06` com o motor de conexões, fontes `.puml` para todos), documentar UC12, UC13 e UC14, marcar documentos antigos como históricos.
- **Regras de agentes de IA:** reduzir `.cursorrules` e `.github/copilot-instructions.md` a ponteiros para o `AGENTS.md`.

### 10.4 Pendências menores identificadas na Onda 2

- Ainda passam de 35 linhas: `corrigir_ocorrencia.executar` (54), `anexar_evidencia.executar` (44), `apreensoes.executar` (42), `autenticar_usuario.executar` (42), o mapeador `para_detalhe` (45) e, no domínio, as fábricas `Ocorrencia.registrar` (57), `ComunicacaoInteragencias.criar` (53), `MedidaProtetiva.conceder` (51) e `Ocorrencia.corrigir` (43).
- Comandos de **criação** (cadastrar, instaurar, solicitar, conceder) e `VincularOcorrenciasInquerito` não usam o `ComandoAuditado`, que hoje cobre só comandos sobre algo que já existe. Um template irmão para criação é uma evolução natural.
- `ConfirmarCienciaAlerta` aceita o id de **qualquer** notificação, não só de alertas de criticidade. Não é grave, mas vale uma correção com teste de regressão.

### 10.5 Sugestão de ordem para continuar

1. **Integrar a Onda 2 na `dev`** (está só na branch `matheus-Fastapi`), com CI verde.
2. **Traduções faltando** (Onda 5): rápido, sem risco e melhora a experiência imediatamente.
3. **Ícones de conexão por `tipo`** (Onda 4, 🟢): já desbloqueado pela Onda 2.
4. **Repositório base versionado** (Onda 3, 🔴), depois os **Mappers** (🟠): completam o trabalho de persistência.
5. **Dividir o `di.py`** (Onda 3, 🔴), isolado, com a jornada completa verde antes e depois.
6. **`<TempoRealProvider>`** (Onda 4, 🔴) e, em paralelo, a quebra das páginas gigantes (🟠), uma por PR.

Lembrete das regras: um 🔴 por vez, cada item num PR pequeno, refatoração sem mudar o que os testes esperam, e `./scripts/verificar.sh` verde antes de cada PR.

---

## 11. Glossário rápido

| Termo | Explicação curta |
| :--- | :--- |
| **Agregado / Entidade** | Objeto central do negócio com identidade própria (Ocorrência, Viatura, Inquérito, Medida). |
| **Arquitetura hexagonal** | Organização em camadas em que as regras de negócio não dependem da tecnologia. |
| **Auditoria** | Registro imutável de quem fez o quê e quando (RNF03). |
| **Caso de uso** | Uma funcionalidade do sistema descrita como sequência de passos. |
| **Commit (git)** | Um "ponto salvo" no histórico do código, com uma mensagem explicando a mudança. |
| **Commit (banco)** | A confirmação de uma transação: tudo o que foi feito passa a valer. |
| **Composition root (`di.py`)** | O único lugar que monta o sistema, ligando cada contrato ao seu executor. |
| **Concorrência otimista** | Técnica com número de versão que impede um usuário de sobrescrever sem querer a alteração de outro. |
| **Cobertura de testes** | Porcentagem do código executada pelos testes. |
| **Data Mapper** | Peça que traduz dados de um formato para outro. |
| **Domain Service** | Regra de negócio que envolve várias entidades e por isso não pertence a uma só. |
| **DTO** | "Envelope" de dados com campos bem definidos para levar informações entre camadas. |
| **E2E (ponta a ponta)** | Teste que exercita o sistema inteiro, como um usuário faria. |
| **Enum** | Lista fechada de valores com nome. |
| **Fake** | Peça falsa usada em testes no lugar de algo real (como o banco de dados). |
| **Hash SHA-256** | "Impressão digital" de um texto; qualquer alteração no texto muda o hash. |
| **i18n** | Internacionalização: suporte a vários idiomas (pt/en). |
| **Mixin** | Pacote de comportamento reaproveitável que pode ser acoplado a várias classes. |
| **Parameter Object** | Ficha que agrupa parâmetros ajustados em conjunto. |
| **Policy** | Tabela central de regras de autorização. |
| **Porta** | Contrato abstrato: diz *o que* fazer, não *como*. |
| **Adaptador** | Implementação concreta de uma porta usando uma tecnologia. |
| **Refatoração** | Reorganizar o código sem mudar o comportamento visível. |
| **Repositório** | Peça responsável por salvar e buscar entidades no banco. |
| **State Machine** | Tabela de transições permitidas entre estados. |
| **Strategy** | Várias formas intercambiáveis de fazer a mesma coisa, cada uma numa peça. |
| **Template Method** | Sequência fixa escrita uma vez, com lacunas preenchidas por cada caso. |
| **Teste de caracterização** | Teste que "fotografa" o comportamento atual antes de uma mudança. |
| **Transação** | Conjunto de operações "tudo ou nada". |
| **Unit of Work (UoW)** | Peça que controla a transação. |
| **Value Object** | Objeto pequeno definido só pelo seu valor (ex.: uma coordenada). |
| **WebSocket** | Canal de comunicação em tempo real entre o servidor e a tela (usado no mapa tático). |
