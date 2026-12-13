# Correção dos padrões P11, P19 e P28 — 07/12/2026

Este documento registra a correção de três padrões de projeto apontados na [`REVISAO_CRITICA_UNIFICADA_2026-12-06.md`](../../REVISAO_CRITICA_UNIFICADA_2026-12-06.md) (§9.1 e §9.2). Para cada um: como estava, o que foi feito, quais padrões passam a ser usados e que papel cumprem no projeto.

| # | Padrão | Situação na revisão | Situação agora |
| :-: | :--- | :-: | :-: |
| P11 | Template Method `ComandoAuditado` (`use_cases/_base.py`) | 🟡 ↓ | ✅ |
| P19 | Strategy (hash, roteador, resolvedor **e motor de conexões**) | 🟡 | ✅ |
| P28 | Template Method para tarefas periódicas (simulador, gerador, orquestrador) | ❌ | ✅ |

Escopo: só o backend (`backend/src`). Nenhum requisito novo, nenhuma migração e nenhuma mudança no contrato HTTP.

---

## 1. P11 — Template Method `ComandoAuditado`

### 1.1 Como era

`ComandoAuditado` (`application/use_cases/_base.py`) fixava a sequência dos comandos que alteram um agregado existente:

```text
autorizar → [carregar → aplicar → salvar → auditar → efeitos → commit] → publicar → saída
```

A revisão apontou três falhas (P11, N-04, N-29):

1. **Um comando auditado novo foi escrito à mão.** `ConfirmarChegadaViatura` repetia a sequência do template e mudava a viatura **antes** de conferir a pré-condição "ordem de despacho ativa". Só não deixava estado errado porque a UoW desfazia a mudança. O motivo provável: o template não previa comandos que leem mais de um agregado (viatura + ordem + ocorrência).

   ```python
   # antes — confirmar_chegada_viatura.py
   async with self._uow:
       viatura = await carregar_viatura(self._viaturas, input_dto.viatura_id)
       viatura.chegar_ao_local(agora)                         # muta primeiro…
       evento = await self._registrar_chegada(ator, viatura, agora)  # …e só aqui busca a ordem ativa
       await self._viaturas.salvar(viatura)
       await self._uow.commit()
   await self._publicador.publicar(evento)
   ```

2. **Não existia variante de criação.** Comandos que criam agregado (`SolicitarLaudo`, `ConcederMedida`, …) repetiam à mão `autorizar → … → salvar → auditar → commit`. Além disso, liam referências e pediam o número sequencial **fora** da transação.

3. **Efeito externo dentro do gancho (N-04 / E-05).** `AnexarLaudo._aplicar` gravava o PDF em disco **antes** da regra de domínio. Laudo já concluído, conclusões curtas, conflito de versão ou falha no commit deixavam um **arquivo órfão**. O template prometia que "qualquer falha desfaz o conjunto", mas o disco não participa da transação.

   ```python
   # antes — anexar_laudo.py
   chave_armazenamento = await self._armazenamento.salvar(...)   # grava…
   entidade.anexar_laudo_concluido(...)                          # …e só então valida
   ```

### 1.2 O que foi feito

| Arquivo | Mudança |
| :--- | :--- |
| `application/use_cases/_base.py` | Um esqueleto único (`_EsqueletoComandoAuditado`) com duas variantes: `ComandoAuditado` (produzir = `_carregar` + `_aplicar`) e **`ComandoCriacaoAuditado`** (produzir = `_criar`). Novo gancho **`_compensar`**, chamado quando a transação falha depois de o agregado ser produzido. Uma falha na compensação vai para o log e não esconde o erro original. |
| `use_cases/viatura/confirmar_chegada_viatura.py` | Passa a herdar de `ComandoAuditado`. O alvo é `AlvoChegada(viatura, ordem, ocorrencia)`. `_carregar` valida **tudo** antes de qualquer mutação, `_aplicar` só muda a viatura e `_efeitos_na_transacao` devolve o evento de tempo real, que o template publica depois do commit. |
| `domain/viatura/entity.py` | `Viatura.exigir_chegada_possivel()` confere a pré-condição de `chegar_ao_local` sem mutar e mantém as mesmas chaves de erro. A construção do `TransicaoInvalidaError` saiu para `_transicao_invalida()`. |
| `use_cases/laudo/solicitar_laudo.py`, `use_cases/medida_protetiva/conceder_medida.py` | Passam a herdar de `ComandoCriacaoAuditado`. Referências, número sequencial e agregado agora ficam **na mesma transação**. |
| `use_cases/laudo/anexar_laudo.py` | Ordem nova: validar no domínio → gravar o PDF → mutar. Se a mutação falhar, o arquivo é removido na hora. Se a falha vier depois (salvar, auditar, commit), `_compensar` o remove. |
| `domain/laudo/entity.py` | `LaudoPericial.exigir_anexavel()` reúne as pré-condições (status aberto e conclusões mínimas), que `anexar_laudo_concluido` reaproveita: a regra continua sendo uma só. |
| `ports/outbound/armazenamento_arquivos.py` + `adapters/outbound/arquivos/armazenamento_disco.py` | Novo método de porta `remover(chave)`, usado **só em compensação**. Ele apaga apenas arquivos de chave válida dentro do diretório configurado (mesma proteção contra *path traversal* da leitura, agora em `_caminho_seguro`). Arquivo de registro já confirmado nunca é apagado (RNF03). |

Sequência atual:

```text
autorizar → [produzir → salvar → auditar → efeitos → commit] → publicar → saída
              │                                         │
              ├─ alteração: carregar → aplicar          └─ falha aqui → _compensar(entidade)
              └─ criação:   criar
```

Adotantes do template: de **13 para 16** (`ConfirmarChegadaViatura`, `SolicitarLaudo` e `ConcederMedida`). O teste `test_comandos_auditados_seguem_o_template` falha se algum deles voltar a ser escrito à mão.

### 1.3 Padrões utilizados

| Padrão | Descrição | Função no projeto |
| :--- | :--- | :--- |
| **Template Method** (GoF) | A classe base define o algoritmo em `executar()` e deixa passos abstratos para as subclasses, que não podem reordenar a sequência. | Garante em todo comando auditado o RNF03: auditoria no mesmo commit da mudança, rollback de tudo em caso de falha e eventos publicados só depois do commit. |
| **Hook Method** | Passo opcional com implementação padrão vazia (`_efeitos_na_transacao`, `_compensar`). | Deixa cada comando acrescentar efeitos (notificação, evento de tempo real, remoção do arquivo) sem mexer no esqueleto. |
| **Compensating Action** (ação de compensação) | Desfaz um efeito que não participa da transação quando ela falha. | Evita PDF órfão no armazenamento quando o laudo não chega a ser gravado no banco (N-04 / E-05). |
| **Guard / pré-condição de domínio** | Métodos `exigir_*` que validam sem mutar. | Permitem "validar antes de mutar" e "validar antes de gravar em disco" sem duplicar a regra: a entidade continua sendo a única dona dela. |
| **Unit of Work** (P05, já existente) | Agrupa as gravações num commit único. | Agora também cobre a numeração sequencial dos comandos de criação migrados. |

### 1.4 Testes

- `tests/unit/use_cases/test_comando_auditado.py`: ordem da variante de criação; rollback sem publicação; compensação em falha de salvar, efeitos e commit; nenhuma compensação quando a falha acontece antes de o agregado ser produzido ou quando tudo dá certo; falha na compensação que não esconde o erro original; adesão dos três comandos migrados.
- `tests/unit/use_cases/test_anexar_laudo_arquivo_orfao.py` (regressão N-04): laudo já concluído e conclusões curtas recusados **sem gravar arquivo**; falha no commit **remove** o arquivo gravado.
- `tests/unit/domain/test_viatura_entity.py` e `test_laudo_entity.py`: pré-condições sem mutação.
- `tests/unit/adapters/test_armazenamento_disco.py`: `remover` apaga a chave, ignora chave ausente e não sai do diretório.
- Os testes existentes de `ConfirmarChegadaViatura` (unitários e HTTP), de `SolicitarLaudo`, de `ConcederMedida` e de `AnexarLaudo` continuam passando **sem alteração**.

---

## 2. P19 — Strategy (motor de conexões)

### 2.1 Como era

A revisão reconhecia três aplicações corretas de Strategy: `HasherSenha` (Argon2), `Roteador` (linha reta / OSRM) e `ResolvedorDestino` (repositórios / sessão). O quarto ponto onde o padrão cabia, o **motor de sugestão de conexões criminais (RF06)**, era um bloco monolítico de 417 linhas dentro do caso de uso `use_cases/inquerito/buscar_conexoes.py`:

- sete funções `_pontuar_*` chamadas em sequência fixa por `_avaliar()`;
- 29 constantes de módulo (`PESO_*`, `TAMANHO_MINIMO_*`, `RAIO_*`, `JANELA_*`) sem agrupamento;
- regra de negócio pura (pontuação) na camada de aplicação, fora do domínio;
- incluir ou trocar um critério obrigava a editar o caso de uso.

A versão com Strategy já tinha sido escrita (`69e8d6c`, `4f33972`, 08/11), mas foi apagada pelo commit de sincronização `41ea95a` (N-26).

### 2.2 O que foi feito

A implementação foi **recuperada do histórico e adaptada** ao código atual: áreas de risco tipadas (`AreaRiscoOutput` em vez de `dict`), sem raio, nome ou nível padrão (os campos agora são obrigatórios) e as mesmas famílias criminais e textos de motivo da versão atual. Os motivos estruturados de `9378837` **não** foram recuperados, porque mudariam o contrato HTTP.

| Arquivo | Conteúdo |
| :--- | :--- |
| `domain/inquerito/motor_conexoes.py` (novo) | `CriterioConexao` (ABC, a estratégia); sete estratégias concretas (`CriterioEnvolvidos`, `CriterioNatureza`, `CriterioTipificacao`, `CriterioItensApreendidos`, `CriterioAreaRisco`, `CriterioProximidade`, `CriterioCorrelacaoTemporal`); `MotorConexoes` (o contexto); `ParametrosMotorConexoes` (`@dataclass(frozen=True)` com pesos, raios e janelas); `ParConexao`, `Avaliacao`, `ResultadoConexao` e `AreaRiscoReferencia` (objetos de valor do motor). Python puro, sem dependência externa. |
| `use_cases/inquerito/buscar_conexoes.py` | De 417 para 111 linhas: autoriza, lê as candidatas, converte as áreas de risco em `AreaRiscoReferencia` (uma área com centro inválido só casa pelos protocolos), chama `MotorConexoes.avaliar` e monta `ConexaoSugeridaOutput`. O motor é injetável pelo construtor (padrão: `MotorConexoes()`). |

```python
# depois — o motor só conhece a abstração
class MotorConexoes:
    def __init__(self, parametros=PARAMETROS_MOTOR_PADRAO, criterios=CRITERIOS_PADRAO): ...
    def avaliar(self, pivo, candidata, areas_risco=()) -> ResultadoConexao:
        par = ParConexao(pivo, candidata, areas_risco, self.parametros)
        for criterio in self._criterios:
            criterio.avaliar(par)
        ...
```

A **ordem** dos critérios em `CRITERIOS_PADRAO` é parte da regra. Proximidade moderada e correlação temporal só pontuam quando um critério anterior já encontrou vínculo substantivo (pessoa, causa delituosa ou área de risco em comum). O teste `test_ordem_padrao_dos_criterios_poe_proximidade_e_tempo_por_ultimo` fixa essa ordem.

### 2.3 Padrões utilizados

| Padrão | Descrição | Função no projeto |
| :--- | :--- | :--- |
| **Strategy** (GoF) | Família de algoritmos intercambiáveis atrás de uma interface comum; o contexto delega sem conhecer as classes concretas. | Cada critério de conexão (pessoa, natureza, tipificação, itens, área de risco, proximidade, tempo) é uma estratégia. Um critério novo entra como classe nova na sequência injetada, sem alterar o motor nem os outros critérios (OCP). |
| **Parameter Object** (P20, parcial) | Agrupa parâmetros que variam juntos num objeto imutável. | `ParametrosMotorConexoes` substitui as 29 constantes soltas e segue a regra do `AGENTS.md` para heurísticas. Também é injetável, o que permite calibrar pesos em teste ou por configuração. |
| **Domain Service** | Regra de negócio sem dono natural entre as entidades, no domínio. | A pontuação de conexões saiu da camada de aplicação e virou serviço de domínio puro, testável sem fakes. |
| **Value Object** | Objetos imutáveis sem identidade. | `AreaRiscoReferencia` e `ResultadoConexao` isolam o motor do DTO de saída da aplicação (`AreaRiscoOutput`), então o domínio não importa `application/`. |

As três estratégias já existentes (hash, roteador e resolvedor) não mudaram.

### 2.4 Testes

- `tests/unit/use_cases/test_conexoes_caracterizacao.py` (recuperado de `4f33972` e adaptado): fixa textos e pontuações exatos de cada critério. Foi executado **antes** da extração, contra o código monolítico, e passou; continuou passando depois dela. É a prova de que o comportamento foi preservado.
- `tests/unit/domain/test_motor_conexoes.py` (recuperado de `69e8d6c` e adaptado): parâmetros padrão e imutáveis, ordem dos critérios, pesos injetados mudam a pontuação, pontuação mínima decide a relevância, um critério novo entra sem alterar o motor, critérios intercambiáveis e área sem centro válido.
- Os testes existentes `test_buscar_conexoes_inquerito.py` e `test_inquerito_vinculos_e_conexoes.py` passam sem alteração.

---

## 3. P28 — Template Method para tarefas periódicas

### 3.1 Como era

As três tarefas de fundo da demonstração (`adapters/inbound/simulador/`) tinham **cada uma** a sua cópia de `ligado`, `status`, `ligar`, `desligar` e `_loop`, com `asyncio.Event`, `create_task`, espera com `wait_for`, desligamento com prazo de 2 s e cancelamento. As cópias já divergiam:

| Aspecto | `SimuladorTelemetria` | `GeradorOcorrencias` | `OrquestradorDespacho` |
| :--- | :--- | :--- | :--- |
| `ligar()` | **síncrono, devolve `None`** | `async`, devolve `bool` | `async`, devolve `bool` |
| `tick()` | devolve `int` | devolve `int` | **devolve `None`** |
| Intervalo mínimo | nenhum | 1 s (`ValueError`) | 1 s (`ValueError`) |
| Primeiro ciclo | imediato | depois do intervalo | imediato |
| Onde conta `ticks` | fim do `tick` (não conta se falhar) | `finally` | `finally` |

Quem chamava precisava saber de cada diferença: o router fazia `sim.ligar()` sem `await` e `await orq.ligar()`. Era o "contratos divergentes (`None` × `bool`)" da revisão.

### 3.2 O que foi feito

| Arquivo | Mudança |
| :--- | :--- |
| `adapters/inbound/simulador/tarefa_periodica.py` (novo) | Classe abstrata `TarefaPeriodica` com o ciclo de vida inteiro: `ligado`, `status()`, `ligar()`, `desligar()`, `tick()`, `_laco()` e `_aguardar_intervalo()`. Configuração por atributos de classe: `NOME`, `INTERVALO_MINIMO_SEGUNDOS` e `ESPERAR_ANTES_DO_PRIMEIRO_CICLO`. |
| `simulador_telemetria.py`, `gerador_ocorrencias.py`, `orquestrador_despacho.py` | Herdam de `TarefaPeriodica` e implementam só o que é delas: `_ciclo()` (o trabalho), `_status_especifico()` (contadores próprios), `_pode_iniciar()` (gerador e orquestrador conferem os usuários do seed) e `_apos_ciclo(acoes)` (`geradas`, `posicoes_emitidas`, `ocioso`). Juntas, perderam 121 linhas de código duplicado. |
| `adapters/inbound/http/v1/viaturas_router.py` | `await sim.ligar()`, igual às outras tarefas. |

Contrato único (template):

```text
ligar() -> bool           : idempotente; False quando _pode_iniciar() recusa
laço                      : [espera, se ESPERAR_ANTES_DO_PRIMEIRO_CICLO] → { tick → espera } até desligar
tick() -> int             : ticks += 1; acoes = _ciclo(); _apos_ciclo(acoes); devolve o número de ações
desligar()                : espera o ciclo em curso por até 2 s e então cancela
status() -> dict          : {ligado, intervalo_segundos, ticks} + _status_especifico()
erro no ciclo             : vai para o log e o laço segue
```

As respostas de `GET/POST /v1/simulador` mantêm os mesmos campos.

### 3.3 Padrões utilizados

| Padrão | Descrição | Função no projeto |
| :--- | :--- | :--- |
| **Template Method** (GoF) | `ligar`/`_laco`/`tick`/`desligar` são fixos; `_ciclo` e `_status_especifico` são os passos abstratos. | Um só lugar para o ciclo de vida das tarefas de fundo, com o mesmo contrato para quem as chama (router, `main.py` e `encerrar_singletons` em `di.py`). |
| **Hook Method** | `_pode_iniciar` e `_apos_ciclo`, com padrão neutro. | Pré-condição de partida (usuários do seed) e contadores próprios sem sobrescrever o ciclo. |
| **Configuração por atributo de classe** | Constantes declarativas na subclasse (`NOME`, intervalo mínimo, espera inicial). | As diferenças legítimas (o gerador espera o primeiro intervalo; gerador e orquestrador exigem 1 s ou mais) ficam explícitas, e não espalhadas em cópias do laço. |
| **Driving Adapter** (hexagonal, já existente) | Adaptador que chama a porta de entrada. | Inalterado: as tarefas continuam chamando os mesmos casos de uso que o GPS real, o formulário e o Operador humano chamam. |

### 3.4 Testes

- `tests/unit/adapters/test_tarefa_periodica.py` (novo, 10 testes): `tick` conta o ciclo e devolve as ações; ciclo que falha conta com 0 ações; `status` comum + específico; `ligar` idempotente e `desligar` para o laço; pré-condição recusada não liga; erro no ciclo não derruba o laço; primeiro ciclo imediato × adiado; intervalo abaixo do mínimo recusado; e o teste de contrato que exige que **as três tarefas** herdem de `TarefaPeriodica` sem sobrescrever `ligar`, `desligar` nem `tick`. Os testes de laço esperam a condição com prazo, em vez de um `sleep` fixo, para não depender da carga da máquina.
- Os testes existentes do simulador, do gerador e do orquestrador passam. O único ajuste foi em `test_simulador_liga_e_desliga`: `sim.ligar()` passou a ser `assert await sim.ligar() is True`, por causa da mudança de contrato.

---

## 4. Mudanças de comportamento intencionais

| Onde | Antes | Agora | Motivo |
| :--- | :--- | :--- | :--- |
| `SolicitarLaudo`, `ConcederMedida` | Referências e número sequencial lidos **fora** da transação | Dentro da mesma transação do agregado e da auditoria | Número e agregado são confirmados ou desfeitos juntos, como já fazem `RegistrarOcorrenciaPolicial` e `DespacharViatura` |
| `AnexarLaudo` | Grava o PDF e depois valida | Valida, grava e muta; remove o PDF se a transação falhar | N-04 / E-05 |
| `ConfirmarChegadaViatura` | Muta a viatura e depois busca a ordem ativa | Valida viatura e ordem antes de mutar | Regra "validar antes de mutar" (N-29). As chaves de erro e os status HTTP são os mesmos |
| `SimuladorTelemetria.ligar()` | Síncrono, sem retorno | `async`, devolve `bool` | Contrato único (P28) |
| `OrquestradorDespacho.tick()` | Devolve `None` | Devolve encerramentos + despachos do ciclo | Contrato único (P28) |
| `SimuladorTelemetria.tick()` com exceção | Não contava o ciclo | Conta o ciclo, com 0 posições | Mesma contagem nas três tarefas |
| Logs de ligar/desligar das tarefas | Texto próprio por tarefa | Texto comum com o `NOME` da tarefa | Template único |

Fora do escopo dos três padrões, mas necessário para o lint passar: a ordem dos imports em `infrastructure/di.py` e `infrastructure/singleton.py` foi corrigida com `ruff --fix` (N-01 da revisão, que deixava o CI do backend vermelho).

---

## 5. O que ficou de fora

- **Outros comandos de criação** (`InstaurarInquerito`, `RegistrarOcorrenciaPolicial`, `CadastrarViatura`, ofícios interagências) ainda não usam `ComandoCriacaoAuditado`. O template está pronto para eles; `InstaurarInquerito` precisaria de um alvo composto (inquérito + ocorrências vinculadas), como foi feito com a chegada da viatura.
- **Evidência órfã (E-06).** `AnexarEvidencia` não usa o template e continua sem compensação. A porta `remover` já existe para essa correção.
- **P20 completo.** `ParametrosAreasRisco` (manchas criminais, `76eb2b3`) não foi recuperado; só o motor de conexões ganhou o seu Parameter Object.
- **Duplicação da chegada por GPS × manual (N-29).** `RegistrarPosicaoViatura._detectar_chegada` ainda monta o evento com formato diferente do da confirmação manual.

---

## 6. Verificação

`./scripts/verificar.sh --rapido` (07/12/2026):

| Etapa | Resultado |
| :--- | :--- |
| Contratos da arquitetura hexagonal (import-linter) | 4 mantidos, 0 quebrados |
| Lint (ruff) | Sem erros |
| Testes do backend (sem E2E) | **1270 passaram** (eram 1214; +56 novos), cobertura total de 98% e piso por arquivo atendido |
| Tipos do frontend (tsc) | OK |
| Mobile (format, analyze, test) | 150 testes passaram |

Os testes E2E, o build do Vite e o `npm audit` (modo completo) não foram executados nesta rodada. O `npm audit` já estava vermelho por N-25, sem relação com esta mudança.
