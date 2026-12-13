# Guia explicado das mudanças nos padrões P11, P19 e P28 (07/12/2026)

> **Para quem é este documento:** para quem quer entender **o que mudou**, **para que serve cada mudança** e **qual a diferença entre o antes e o depois**, sem precisar ler o código. Cada termo técnico é explicado na primeira vez que aparece.
>
> **Documento técnico de origem:** [`CORRECAO_PADROES_P11_P19_P28_2026-12-07.md`](CORRECAO_PADROES_P11_P19_P28_2026-12-07.md). Ele traz os arquivos, os testes e a verificação. Este guia é a versão comentada.
>
> **Motivação:** a [`REVISAO_CRITICA_UNIFICADA_2026-12-06.md`](../../REVISAO_CRITICA_UNIFICADA_2026-12-06.md) (§9) marcou três padrões de projeto como incompletos ou ausentes: P11 🟡, P19 🟡 e P28 ❌. Os três passaram a ✅.

---

## Sumário

1. [Vocabulário mínimo](#1-vocabulário-mínimo)
2. [Resumo em uma tabela](#2-resumo-em-uma-tabela)
3. [P11 — O "roteiro obrigatório" dos comandos auditados](#3-p11--o-roteiro-obrigatório-dos-comandos-auditados)
4. [P19 — O motor de conexões dividido em critérios trocáveis](#4-p19--o-motor-de-conexões-dividido-em-critérios-trocáveis)
5. [P28 — Um único "relógio de ponto" para as tarefas automáticas](#5-p28--um-único-relógio-de-ponto-para-as-tarefas-automáticas)
6. [O que muda para quem usa o sistema](#6-o-que-muda-para-quem-usa-o-sistema)
7. [O que muda para quem programa](#7-o-que-muda-para-quem-programa)
8. [Como sabemos que nada quebrou](#8-como-sabemos-que-nada-quebrou)
9. [Lista completa de arquivos alterados](#9-lista-completa-de-arquivos-alterados)

---

## 1. Vocabulário mínimo

| Termo | O que significa | Comparação |
| :--- | :--- | :--- |
| **Padrão de projeto** | Uma solução conhecida, e com nome, para um problema que se repete em software | "Viga", "pilar" e "laje" na engenharia civil |
| **Caso de uso / comando** | O passo a passo de uma funcionalidade ("anexar laudo", "conceder medida") | O procedimento operacional padrão de um atendimento |
| **Agregado** | Um objeto importante do negócio, com identidade própria (ocorrência, viatura, laudo) | Um processo físico com número de capa |
| **Transação** | Um conjunto de gravações no banco que vale por inteiro ou é desfeito por inteiro | Um contrato assinado por todas as partes ou rasgado |
| **Auditoria** | O registro permanente de quem fez o quê e quando (RNF03) | O livro de ocorrências da delegacia |
| **Template Method** | Uma classe base fixa a **ordem** dos passos; as subclasses só preenchem o conteúdo de cada passo | Um formulário com campos em ordem fixa: cada setor preenche, ninguém reordena |
| **Strategy** | Várias formas intercambiáveis de fazer a mesma coisa, atrás de uma interface comum | Peritos de áreas diferentes: o delegado pede "o laudo" sem precisar saber como cada um trabalha |
| **Gancho (*hook*)** | Um passo opcional do roteiro, que por padrão não faz nada | Um campo "observações" que só é preenchido quando necessário |
| **Compensação** | Desfazer à mão algo que a transação não desfaz sozinha | Se o contrato foi rasgado, devolver também o documento que já tinha sido entregue |

---

## 2. Resumo em uma tabela

| Padrão | Problema que existia | O que foi feito | Para que serve |
| :--- | :--- | :--- | :--- |
| **P11** Template Method `ComandoAuditado` | Comandos auditados escritos fora do roteiro; nenhum roteiro para **criar** registros; PDF de laudo podia ficar **órfão** no disco | Roteiro único com duas variantes (alterar e criar) e passo de **compensação**; três comandos migrados; laudo valida antes de gravar o arquivo | Garantir que **todo** comando audita, desfaz tudo em caso de erro e não deixa lixo fora do banco |
| **P19** Strategy | O motor que sugere conexões entre ocorrências era um bloco único de 417 linhas, com 29 constantes soltas, na camada errada | Cada critério virou uma **estratégia** própria no domínio; pesos e raios agrupados num objeto | Permitir acrescentar ou calibrar critérios **sem mexer no motor** |
| **P28** Template Method para tarefas periódicas | Simulador, gerador e orquestrador tinham **três cópias** do mesmo laço, com contratos diferentes | Uma classe base `TarefaPeriodica` com o ciclo de vida inteiro; cada tarefa só diz o que faz a cada ciclo | Um **contrato único** para ligar, desligar e acompanhar as tarefas automáticas |

---

## 3. P11 — O "roteiro obrigatório" dos comandos auditados

### 3.1 O que é

Todo comando que altera dados no SGOPI precisa seguir a mesma ordem para cumprir o RNF03 (imutabilidade e auditoria):

```text
conferir permissão → [buscar → aplicar a regra → salvar → registrar na auditoria → efeitos extras → confirmar] → avisar as telas → responder
```

O trecho entre colchetes é **uma única transação**: ou tudo é gravado, ou nada é. O aviso às telas (tempo real) só sai **depois** da confirmação, para ninguém ver uma mudança que foi desfeita.

Esse roteiro já existia como `ComandoAuditado`, mas tinha três lacunas.

### 3.2 O que mudou e para que

#### a) Roteiro para **criar** registros (antes só existia para **alterar**)

| | Antes | Depois |
| :--- | :--- | :--- |
| Comandos de criação | Cada um repetia o roteiro à mão (`SolicitarLaudo`, `ConcederMedida`…) | Herdam de `ComandoCriacaoAuditado` e só dizem **como criar** o registro |
| Número sequencial (ex.: `LP-2026-000001`) | Pedido **fora** da transação | Pedido **dentro** da transação, junto com o registro e a auditoria |

**Para que:** um comando novo de criação não precisa mais lembrar da ordem certa, porque o roteiro garante. E o número e o registro passam a ser confirmados (ou desfeitos) juntos.

#### b) Comandos que olham **vários registros** ao mesmo tempo

A confirmação manual de chegada da viatura (Operador pelo rádio) envolve três registros: a **viatura**, a **ordem de despacho** e a **ocorrência**. Como o roteiro antigo pensava em um registro só, esse comando tinha sido escrito à mão e numa ordem arriscada:

| | Antes | Depois |
| :--- | :--- | :--- |
| Ordem | Mudava a viatura para OPERANDO **e só depois** conferia se havia ordem de despacho ativa | Confere **tudo** primeiro (viatura pode chegar? há ordem ativa? a ocorrência existe?) e **só então** muda a viatura |
| Estrutura | Roteiro copiado à mão | Herda de `ComandoAuditado`; os três registros viajam juntos num "pacote" (`AlvoChegada`) |
| Se faltar a ordem ativa | A mudança era desfeita pela transação ("funcionava por sorte") | A mudança nem chega a acontecer |

**Para que:** aplicar a regra "valide antes de mudar", que o projeto adota em todo lugar, e mostrar que o roteiro serve também para comandos com mais de um registro.

Para conferir sem mudar nada, a viatura ganhou o método `exigir_chegada_possivel()`. As mensagens e os códigos de erro são **os mesmos** de antes.

#### c) Passo de **compensação** para efeitos fora do banco (o PDF órfão)

Ao anexar um laudo pericial, o PDF vai para o **disco** e os dados vão para o **banco**. O disco não participa da transação: se o banco desfaz, o arquivo fica lá.

| Situação | Antes | Depois |
| :--- | :--- | :--- |
| Laudo já concluído recebe novo anexo | O PDF novo era **gravado** e depois a regra recusava → arquivo órfão | A regra recusa **antes**; nada é gravado |
| Conclusões técnicas curtas demais | PDF gravado, depois recusado → arquivo órfão | Recusado antes de gravar |
| Falha ao confirmar no banco (ex.: conflito de versão) | PDF ficava no disco sem nenhum registro apontando para ele | O passo `_compensar` **apaga** o PDF que acabou de ser gravado |

**Para que:** cumprir a promessa do roteiro ("qualquer falha desfaz o conjunto") também para o que está fora do banco.

Para isso:
- O laudo ganhou `exigir_anexavel()`, que confere as regras sem mudar nada.
- A porta de armazenamento ganhou `remover(chave)`. Ela só é usada para compensação, nunca apaga arquivo de registro já confirmado e não sai da pasta configurada.

### 3.3 Diferença em uma imagem

```text
ANTES                                          DEPOIS
─────                                          ──────
ComandoAuditado (só alteração)                 _EsqueletoComandoAuditado (roteiro único)
  └ 13 comandos                                  ├ ComandoAuditado      → carregar + aplicar
                                                 │   └ 14 comandos (+ ConfirmarChegadaViatura)
ConfirmarChegadaViatura (à mão)                  └ ComandoCriacaoAuditado → criar
SolicitarLaudo (à mão)                               └ SolicitarLaudo, ConcederMedida
ConcederMedida (à mão)                         + gancho _compensar (usado por AnexarLaudo)
AnexarLaudo: grava PDF → valida                AnexarLaudo: valida → grava PDF → (falhou? apaga)
```

---

## 4. P19 — O motor de conexões dividido em critérios trocáveis

### 4.1 O que é

No RF06 (inquéritos), o sistema sugere ao Delegado ocorrências que podem estar ligadas a uma ocorrência de referência. Para cada candidata ele soma pontos por **critério**:

| Critério | Exemplo de motivo exibido |
| :--- | :--- |
| Mesma pessoa | "Mesmo suspeito identificado: João Pereira Lima" |
| Mesma natureza ou família criminal | "Naturezas criminais afins: Roubo a Transeunte e Extorsão" |
| Mesma tipificação penal | "Tipificação penal coincidente: Art. 157" |
| Mesma placa ou número de série apreendido | "Veículo com mesma placa envolvido: ABC1D23" |
| Mesma área de risco | "Ambas ocorreram na mesma Área de Risco: Zona Norte [Nível CRITICA]" |
| Proximidade geográfica | "Local imediato (< 300m de distância: 100m)" |
| Proximidade no tempo | "Fatos ocorridos no mesmo intervalo de 24h" |

### 4.2 O que mudou e para que

| | Antes | Depois |
| :--- | :--- | :--- |
| Onde ficava a regra | No caso de uso (`application/`), misturada com a busca no banco | No **domínio** (`domain/inquerito/motor_conexoes.py`), em Python puro |
| Forma | Um bloco de 417 linhas com 7 funções chamadas em sequência fixa | 7 **classes-critério** (estratégias) e um `MotorConexoes` que só conhece "um critério" |
| Pesos, raios e janelas | 29 constantes soltas no topo do arquivo | Um objeto só: `ParametrosMotorConexoes` (imutável e injetável) |
| Acrescentar um critério | Editar o motor e o caso de uso | Criar uma classe nova e incluí-la na lista; o motor não muda |
| Calibrar um peso em teste | Impossível sem alterar a constante global | `MotorConexoes(replace(PARAMETROS_MOTOR_PADRAO, peso_mesma_natureza=100))` |
| Caso de uso `BuscarConexoesOcorrencia` | 417 linhas | 111 linhas: busca, converte, chama o motor e monta a resposta |

**Para que:**
1. A regra de negócio fica onde o `AGENTS.md` manda, no domínio.
2. Cada critério pode ser testado e calibrado isoladamente.
3. Critérios novos entram sem risco de quebrar os antigos (princípio aberto/fechado, o "O" do SOLID).

**Uma regra que continua valendo:** a **ordem** dos critérios importa. Proximidade e tempo só pontuam quando um critério anterior já achou um vínculo de verdade (pessoa, crime ou área em comum). Isso evita sugerir dois fatos só porque aconteceram perto ou na mesma semana. Um teste trava essa ordem.

**De onde veio o código:** a versão com Strategy já tinha sido escrita em novembro (commit `69e8d6c`) e foi apagada sem querer por um commit de sincronização (N-26). Ela foi **recuperada e adaptada** ao código atual, que hoje usa áreas de risco tipadas no lugar de dicionários.

### 4.3 Diferença para o usuário

**Nenhuma.** As mesmas ocorrências são sugeridas, com a mesma pontuação e os mesmos textos de motivo. Isso está garantido pelos testes de caracterização: eles foram rodados **antes** da mudança, no código antigo, e **depois** dela, no novo, e passaram nas duas vezes.

---

## 5. P28 — Um único "relógio de ponto" para as tarefas automáticas

### 5.1 O que é

Na demonstração, três tarefas rodam sozinhas em segundo plano, cada uma no seu ritmo:

| Tarefa | O que faz a cada ciclo | Intervalo padrão |
| :--- | :--- | :--- |
| `SimuladorTelemetria` | Move as viaturas no mapa (finge ser o GPS) | 1 s |
| `GeradorOcorrencias` | Registra uma ocorrência fictícia para a fila do Delegado | 120 s |
| `OrquestradorDespacho` | Despacha viaturas para ocorrências validadas e encerra atendimentos vencidos | 5 s |

### 5.2 O que mudou e para que

Antes, cada tarefa tinha a **sua própria cópia** do mecanismo de ligar, repetir, esperar e desligar, e as cópias tinham se afastado:

| Comportamento | Simulador (antes) | Gerador (antes) | Orquestrador (antes) | **As três (depois)** |
| :--- | :--- | :--- | :--- | :--- |
| `ligar()` | síncrono, sem resposta | assíncrono, responde sim/não | assíncrono, responde sim/não | **assíncrono, responde sim/não** |
| `tick()` (um ciclo) | devolve nº de posições | devolve 0 ou 1 | **não devolve nada** | **devolve o nº de ações do ciclo** |
| Ciclo que dá erro conta como `tick`? | não | sim | sim | **sim (com 0 ações)** |
| Intervalo mínimo | nenhum | 1 s | 1 s | declarado em cada tarefa (`INTERVALO_MINIMO_SEGUNDOS`) |
| Primeiro ciclo | imediato | após o intervalo | imediato | declarado em cada tarefa (`ESPERAR_ANTES_DO_PRIMEIRO_CICLO`) |
| Código do laço | cópia própria | cópia própria | cópia própria | **um só**, em `tarefa_periodica.py` |

Agora existe a classe `TarefaPeriodica`, que cuida de:

```text
ligar → (pode iniciar? ex.: usuários do seed existem) → repetir { ciclo → esperar } → desligar (espera até 2 s, depois cancela)
```

Cada tarefa só informa:
- **o que faz num ciclo** (`_ciclo`);
- **quais números próprios mostra** no status (`_status_especifico`);
- opcionalmente, **se pode iniciar** (`_pode_iniciar`) e **o que contar ao fim do ciclo** (`_apos_ciclo`).

**Para que:**
1. Quem liga e desliga as tarefas (rota `/v1/simulador`, inicialização do servidor, desligamento ordenado) trata as três **do mesmo jeito**.
2. Uma correção no laço (por exemplo, no desligamento) vale para as três de uma vez.
3. Uma quarta tarefa no futuro só precisa escrever o próprio ciclo.

As três classes ficaram 121 linhas menores no total.

### 5.3 Diferença para o usuário

**Nenhuma visível.** As respostas de `GET /v1/simulador`, `POST /v1/simulador/ligar` e `POST /v1/simulador/desligar` têm os mesmos campos. As mensagens de log de "ligado/desligado" passaram a ter um texto padrão com o nome da tarefa.

---

## 6. O que muda para quem usa o sistema

| Quem | Diferença percebida |
| :--- | :--- |
| Perito / Delegado (laudos) | Ao tentar anexar um laudo já concluído ou com conclusões curtas, a mensagem de erro é a mesma; a diferença é que **nenhum arquivo sobra no servidor** |
| Delegado (medidas e laudos novos) | Nenhuma. O número de referência continua sendo gerado do mesmo jeito, agora junto com o registro na mesma transação |
| Operador (confirmação de chegada) | Nenhuma: mesmas respostas (200, 403, 404, 409, 422) e mesmos códigos de erro |
| Delegado (sugestão de conexões) | Nenhuma: mesmas sugestões, pontuações e motivos |
| Quem usa o painel do simulador | Nenhuma: mesmos campos de status |

Para o usuário, os ganhos são de **integridade** (sem arquivo órfão e com número e registro gravados juntos) e de **robustez**. Não há funcionalidade nova.

---

## 7. O que muda para quem programa

| Se você vai… | Agora faça assim |
| :--- | :--- |
| Criar um **comando que altera** um registro e audita | Herde de `ComandoAuditado` e implemente `_autorizar`, `_carregar`, `_aplicar`, `_salvar` e `_saida`. Se o comando lê vários registros, devolva um "pacote" em `_carregar` (veja `AlvoChegada`) |
| Criar um **comando que cria** um registro e audita | Herde de `ComandoCriacaoAuditado` e implemente `_autorizar`, `_criar` (que devolve o registro e o evento de auditoria), `_salvar` e `_saida` |
| Gravar algo **fora do banco** dentro de um comando | Valide primeiro no domínio (`exigir_*`), grave depois e desfaça em `_compensar` |
| Validar sem mudar o registro | Use ou crie um método `exigir_*` na entidade, como `Viatura.exigir_chegada_possivel` e `LaudoPericial.exigir_anexavel` |
| Acrescentar um **critério de conexão** | Crie uma subclasse de `CriterioConexao` em `motor_conexoes.py` e inclua-a em `CRITERIOS_PADRAO`, na posição certa |
| Ajustar **pesos/raios** das conexões | Altere os padrões de `ParametrosMotorConexoes` ou injete outro objeto no `MotorConexoes` |
| Criar uma **tarefa automática** nova | Herde de `TarefaPeriodica`, defina `NOME` e implemente `_ciclo` e `_status_especifico` |
| Implementar a porta `ArmazenamentoArquivos` (ex.: nuvem) | Implemente também `remover(chave)` |

Mudanças de assinatura que podem afetar código existente:
- `SimuladorTelemetria.ligar()` agora precisa de `await` e devolve `bool`.
- `OrquestradorDespacho.tick()` agora devolve `int`.
- `ArmazenamentoArquivos` ganhou o método abstrato `remover`, então qualquer implementação (inclusive *fakes* de teste) precisa dele.

---

## 8. Como sabemos que nada quebrou

| Rede de proteção | O que garante |
| :--- | :--- |
| 1214 testes que já existiam | Passaram todos. Só um precisou de ajuste, por causa da mudança de contrato (`await sim.ligar()`) |
| 56 testes novos (total 1270) | Cobrem o roteiro de criação, a compensação, as pré-condições, o PDF órfão, o motor de conexões e o ciclo das tarefas |
| Testes de caracterização do motor | Passaram **antes e depois** da extração: as sugestões não mudaram |
| `import-linter` | O motor no domínio não importa nada de fora (4 contratos mantidos, 0 quebrados) |
| `ruff` | Sem erros de lint |
| Cobertura | 98% no backend, com o piso por arquivo atendido |
| Frontend (`tsc`) e mobile (150 testes) | Sem impacto |

Não rodaram nesta rodada: testes E2E, build do frontend e `npm audit`. O `npm audit` já estava vermelho antes por N-25, sem relação com estas mudanças.

---

## 9. Lista completa de arquivos alterados

### Novos

| Arquivo | Para que |
| :--- | :--- |
| `backend/src/domain/inquerito/motor_conexoes.py` | Motor de conexões com Strategy e `ParametrosMotorConexoes` (P19) |
| `backend/src/adapters/inbound/simulador/tarefa_periodica.py` | Classe base das tarefas automáticas (P28) |
| `backend/tests/unit/domain/test_motor_conexoes.py` | Testes do motor no domínio |
| `backend/tests/unit/use_cases/test_conexoes_caracterizacao.py` | Caracterização das sugestões (antes e depois iguais) |
| `backend/tests/unit/use_cases/test_anexar_laudo_arquivo_orfao.py` | Regressão do PDF órfão (N-04) |
| `backend/tests/unit/adapters/test_tarefa_periodica.py` | Ciclo de vida e contrato único das tarefas |

### Alterados

| Arquivo | O que mudou | Padrão |
| :--- | :--- | :-: |
| `application/use_cases/_base.py` | Roteiro único com variantes de alteração e criação + gancho `_compensar` | P11 |
| `application/use_cases/viatura/confirmar_chegada_viatura.py` | Passa a usar o roteiro; valida antes de mudar | P11 |
| `application/use_cases/laudo/solicitar_laudo.py` | Usa a variante de criação | P11 |
| `application/use_cases/medida_protetiva/conceder_medida.py` | Usa a variante de criação | P11 |
| `application/use_cases/laudo/anexar_laudo.py` | Valida antes de gravar o PDF; compensa se falhar | P11 |
| `domain/viatura/entity.py` | `exigir_chegada_possivel()` | P11 |
| `domain/laudo/entity.py` | `exigir_anexavel()` | P11 |
| `application/ports/outbound/armazenamento_arquivos.py` | Método `remover(chave)` na porta | P11 |
| `adapters/outbound/arquivos/armazenamento_disco.py` | Implementa `remover` com a mesma proteção de caminho da leitura | P11 |
| `application/use_cases/inquerito/buscar_conexoes.py` | Delega a pontuação ao motor do domínio (417 → 111 linhas) | P19 |
| `adapters/inbound/simulador/simulador_telemetria.py` | Herda de `TarefaPeriodica` | P28 |
| `adapters/inbound/simulador/gerador_ocorrencias.py` | Herda de `TarefaPeriodica` | P28 |
| `adapters/inbound/simulador/orquestrador_despacho.py` | Herda de `TarefaPeriodica`; `tick` devolve o nº de ações | P28 |
| `adapters/inbound/http/v1/viaturas_router.py` | `await sim.ligar()` | P28 |
| `infrastructure/di.py`, `infrastructure/singleton.py` | Só a ordem dos imports (`ruff --fix`, N-01), para o lint passar | — |
| `tests/fakes/repositorio_laudo_inquerito_fake.py`, `test_acessar_evidencia.py`, `test_anexar_evidencia.py` | *Fakes* de armazenamento ganharam `remover` | P11 |
| `test_comando_auditado.py`, `test_viatura_entity.py`, `test_laudo_entity.py`, `test_armazenamento_disco.py`, `test_viaturas.py` | Testes novos ou ajustados | P11 / P28 |
