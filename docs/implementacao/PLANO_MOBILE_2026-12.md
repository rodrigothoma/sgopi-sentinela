# Plano — conclusão do app mobile (dezembro/2026)

Divisão do restante da implementação do app Flutter (`mobile/`) entre **Fade** e **Gustavo**. O objetivo é fechar o escopo canônico do MVP no celular: **RF01**, **RF04** e **RF02** (AGENTS.md §1). Extras (RF03, RF05–RF10 etc.) ficam fora, salvo decisão da equipe.

## 1. Onde estamos

Já está na `dev` (PR #73 e `f6027be`):

| Papel | O que o app faz hoje |
|---|---|
| Agente | Lista "minhas ocorrências" com filtro por status, registro com GPS do aparelho, envolvidos, tipificações e fotos, detalhe, correção e reenvio de ocorrência devolvida |
| Delegado | Fila de revisão (só `AGUARDANDO_REVISAO`), tela de revisão com validar, devolver e rejeitar |
| Todos | Notificações (polling de 60 s), Ajustes (tema, idioma, sair), visualizador de fotos |
| Operador, Supervisor, Perito, Escrivão, Cidadão | Tela "use o sistema web" |

Os refactors do backend que entraram na `dev` depois do PR #73 **não quebraram** nenhum contrato HTTP usado pelo app: rotas de ocorrência, revisão, evidência e autenticação continuam iguais, e o JSON de notificações é o mesmo.

Para entender o código antes de começar: `mobile/ARQUITETURA.md` (guia didático), `mobile/README.md` (como rodar) e `.claude/skills/mobile-tdd/SKILL.md` (como testar).

## 2. O que falta, em resumo

1. **RF02 — Central** (Operador/Supervisor): mapa em tempo real, sugestões de viatura, despacho e encerramento. Hoje não existe nada disso no app.
2. **RF02 — Terminal da viatura**: o celular da viatura envia a posição GPS com a credencial de dispositivo e recebe a ordem de despacho. Previsto em `docs/DOCUMENTACAO_DE_ENGENHARIA.md` (seção do app móvel e UC02, passo 8).
3. **Tempo real** (WebSocket `/v1/tempo-real`): base para os dois itens acima e para deixar a fila do Delegado e as notificações ao vivo.
4. **Lacunas de RF01/RF04** em relação ao web: um bug, filtros, abas da fila, PDF, local pelo mapa, integridade da narrativa e apreensões no detalhe.
5. **Build de release** utilizável na apresentação.

## 3. Divisão

Critério: o **Fade** fica com o **mapa e a Central do RF02** (painel tático, despacho, local pelo mapa). Como já conhece o código do app, também faz a fundação comum que desbloqueia os dois. O **Gustavo** fica com o **terminal da viatura**: ele implementou os endpoints de viatura e frota no backend, então a credencial, a telemetria e a eventual rota nova da D1 estão no terreno dele. Também fica com as **correções de RF01/RF04** em telas existentes, que são boas para pegar o jeito do Flutter. Os itens P1 podem ser redistribuídos conforme o andamento.

### Fade

| # | Prioridade | Item | Detalhes |
|---|---|---|---|
| F0 ✅ | P0 | **Fundação comum** (primeiro PR, antes de tudo) | Ver §4. Desbloqueia o terminal do Gustavo e o painel. |
| F1 ✅ | P0 | **Painel tático** (nova feature `painel/`) | Aba "Painel" para **Operador** e **Supervisor**. Mapa com `flutter_map` e tiles do OpenStreetMap (mesma escolha do web com Leaflet), viaturas por situação e ocorrências por prioridade, atualizados pelo WebSocket (`PosicaoAtualizada`, `ViaturaSituacaoAlterada`, `ViaturaChegouAoLocal`, `OrdemDeDespachoCriada`, `OcorrenciaDespachada`, `OcorrenciaEncerrada`). Lista das ocorrências `VALIDADA`/`EM_ATENDIMENTO` por prioridade. Referência: `frontend/src/pages/PainelTaticoPage.tsx` e `components/painel/MapaTatico.tsx`. |
| F2 ✅ | P0 | **Sugestões e despacho** | `GET /v1/ocorrencias/{id}/sugestoes-viaturas` (3 mais próximas) → `POST /v1/despachos` com observações. Despacho de apoio quando a ocorrência já está `EM_ATENDIMENTO`. Despacho manual das viaturas `disponiveis_sem_posicao` (RNF04). |
| F3 ✅ | P0 | **Sinal de GPS e modo lista** (RNF04) | Recalcular `sinal` no app a cada 5 s pela regra dos 60 s: viatura sem sinal fica amarela e sai da sugestão automática. Alternar Mapa/Lista; a lista é o substituto quando o mapa falha. |
| F4 ✅ | P1 | **Encerrar atendimento** | `POST /v1/ocorrencias/{id}/encerrar` com desfecho (Operador, Supervisor e Delegado). |
| F5 ✅ | P1 | **Disponibilidade da viatura** | Alternar Disponível/Indisponível (`PATCH /v1/viaturas/{id}/situacao`). O CRUD completo da frota continua só no web. |
| F6 ✅ | P1 | **Local da ocorrência pelo mapa** | No formulário de registro, além do GPS do aparelho, permitir tocar no mapa para marcar o local (fato que aconteceu em outro lugar). Reaproveita o componente de mapa. |
| F7 ✅ | P1 | **Filtros e busca** | Texto, protocolo, natureza e período do fato na lista do Agente e na fila do Delegado (parâmetros que `GET /v1/ocorrencias` já aceita; referência: `FiltrosOcorrencias.tsx`). Combinar com o Gustavo, que mexe na fila em G4. **Feito:** a fila ganhou só a `BarraBuscaOcorrencias` sobre `filtroFilaRevisao.comBusca(...)`; as abas do G4 podem reaproveitar o mesmo widget em cada aba. |
| F8 ✅ | P2 | **Delegado no painel** | No web, o Delegado vê o painel e pode encerrar atendimentos. Dar a ele a aba em modo leitura, mais o F4. |
| F9 ✅ | Extra | **Cartório** (RF06 e RF09, extra aprovado pela equipe) | Aba "Cartório" com inquéritos (instaurar, vincular ocorrências validadas, concluir) e medidas protetivas (conceder, renovar, revogar). Papéis como no backend (`permissoes.py`): só o Delegado gerencia; o Agente vê só as medidas; o Escrivão continua no "use o web". Fora: arquivamento de inquérito (sem rota), conexões criminais e alertas de vencimento por e-mail. |

### Gustavo

| # | Prioridade | Item | Detalhes |
|---|---|---|---|
| G0 ✅ | P0 | **Ambiente e leitura** | Flutter + Android SDK no WSL, rodar o app no celular (`mobile/README.md`), ler `mobile/ARQUITETURA.md` e a skill `mobile-tdd`. Não depende da fundação: dá para começar já. |
| G1 ✅ | P0 | **Bug: "Devolver" em comunicação pública** (bom primeiro item) | O backend recusa devolver ocorrência de origem `PUBLICA` (`backend/src/domain/ocorrencia/entity.py`, `ocorrencia.publica_nao_devolvivel`) e o web esconde o botão. O app não mapeia `origem` e sempre mostra "Devolver". Mapear `origem` (mapper → domain) e esconder a ação com texto explicativo (tela de revisão). Passa por todas as camadas, mas é pequeno. |
| G2 ✅ | P0 | **Terminal da viatura** (nova feature `terminal/`) | Ver §5. Inclui a rota de backend da D1 (`GET /v1/telemetria/ordem-ativa`). |
| G3 ✅ | P0 | **Release acessando backend local** | Hoje o build de release bloqueia HTTP sem TLS (`usesCleartextTraffic` só existe em `android/app/src/debug/AndroidManifest.xml`), então `flutter run --release` com `http://localhost:8000` dá "Servidor indisponível". Criar `network_security_config.xml` liberando texto puro **só** para `localhost`/`127.0.0.1` no release. |
| G4 ✅ | P1 | **Fila do Delegado com abas e ao vivo** | Abas como no web (`frontend/src/utils/ocorrenciaDeepLink.ts`): Aguardando, Em correção, Validadas/Em atendimento, Rejeitadas/Encerradas e Arquivadas. Inserir na hora as novas ocorrências pelo evento `OcorrenciaCriada` do WebSocket. |
| G5 ✅ | P1 | **Notificações ao vivo** | No evento `NOTIFICACAO_EMITIDA`, atualizar o contador e a lista. O polling continua como reserva. |
| G6 ✅ | P1 | **Integridade da narrativa** | Mapear `narrativa_integra` e mostrar "íntegra"/"adulterada" junto do hash (como `OcorrenciaDetalhe.tsx` no web). |
| G7 ✅ | P1 | **Apreensões no detalhe (só leitura)** | O UC04 (passo 4) pede que o Delegado veja os autos de apreensão. Mapear `itens_apreendidos` e exibir. O *registro* de apreensões é RF03 (extra) e fica fora. |
| G8 ✅ | P1 | **Evidência em PDF** | Anexar PDF (o UC01 aceita PDF) e abrir com o app do sistema. Hoje o app só escolhe imagens e mostra "somente no web" para PDF. |
| G9 ✅ | P2 | **CI gera APK** | O job `mobile-build` só roda format/analyze/test. Acrescentar `flutter build apk --debug`. |

**Fora do plano** (extras; só com aprovação da equipe): registrar apreensões (RF03), arquivar/excluir e redefinir prioridade, linha do tempo, exportar CSV, busca global, medidas, ofícios, laudos, inquéritos, indicadores, push notification (FCM) e iOS.

## 4. Fundação comum (F0) — primeiro PR do Fade

Para os dois não brigarem pelos mesmos arquivos, esta parte entra na `dev` **antes** do resto:

1. **Dependências** no `pubspec.yaml`, todas de uma vez: `web_socket_channel` (tempo real), `flutter_map` + `latlong2` (mapa) e `file_picker` (PDF). Depois disso ninguém mais mexe no `pubspec.yaml` sem avisar.
2. **`core/tempo_real/`**:
   - **domain:** `EventoTempoReal {tipo, ocorridoEm, dados}` e a porta `FonteTempoReal { Stream<EventoTempoReal> eventos }`.
   - **data:** adaptador com `web_socket_channel`:
     - token no subprotocolo `['sgopi.bearer', <jwt>]`, nunca na URL;
     - `ping` a cada 25 s;
     - reconexão com espera 1/2/4/8/16/30 s;
     - código 1008 encerra a sessão;
     - ao reconectar, avisa para as telas recarregarem por REST.
   - **Referência:** `frontend/src/services/tempoRealService.ts`. A URL sai do `API_BASE_URL` (`http` → `ws`); o `adb reverse` já cobre o WebSocket.
3. **Papéis e permissões** em `autenticacao/domain/permissao.dart`, espelhando `backend/src/domain/usuario/permissoes.py`: `consultarFrota`, `gerirFrota`, `despacharViatura` e `acompanharAtendimento`.
4. **Abas e rotas:** em `guarda_rotas.dart`, `abasDoPapel` ganha `Aba.painel` para Operador e Supervisor, apontando para uma tela provisória que o Fade substitui no F1. Rota do modo terminal reservada.
5. **Componente de mapa base** em `core/apresentacao/componentes/mapa_sgopi.dart` (tiles OSM, atribuição obrigatória, `userAgentPackageName`). O Fade evolui no painel; o Gustavo reutiliza no terminal para mostrar o destino (se D1 = a).

## 5. Terminal da viatura (G2) — como funciona com o backend atual

**Fatos do backend** (`backend/src/adapters/inbound/http/v1/viaturas_router.py`):

- A credencial `X-Credencial-Dispositivo` serve **só** para `POST /v1/telemetria/posicoes` (`{viatura_id, latitude, longitude, registrada_em}`).
- Quem emite a credencial é Operador ou Supervisor: `POST /v1/viaturas/{id}/credencial-telemetria`. Nenhuma tela do web chama essa rota hoje.
- A posição precisa ter `registrada_em` com fuso, dentro de ±60 s do relógio do servidor e mais nova que a última. Logo **não dá para guardar posições offline** e mandar depois: o backend recusa.
- A **chegada é automática**: a 50 m da ocorrência, a viatura passa de `EM_DESLOCAMENTO` para `OPERANDO`. A resposta do `POST` traz a `situacao` atual da viatura.
- O WebSocket exige JWT de usuário. A credencial de dispositivo não abre o WebSocket.

**Fluxo proposto, sem mudar o backend:**

1. **Configurar o terminal:** um Operador/Supervisor entra no app do celular da viatura, escolhe a viatura e toca em "Usar este aparelho como terminal". O app pede a credencial, guarda no `flutter_secure_storage` (junto com o `viatura_id`) e sai da sessão do operador.
2. **Modo terminal:** tela própria, sem login, com prefixo da viatura, situação, sinal e botão "Iniciar/Parar envio".
3. **Envio de posição:**
   - **Frequência:** a cada 5 s, ou a cada 10 m percorridos, sem passar de 20 s, para o sinal nunca vencer os 60 s.
   - **Tela apagada:** serviço em primeiro plano do Android (notificação fixa do `geolocator`), para continuar enviando com a tela desligada.
   - **Falha:** posição que falhou é descartada.
   - **Erro de relógio:** a recusa `telemetria.timestamp_fora_da_janela` vira aviso "relógio do aparelho fora de hora".
4. **Ordem de despacho:** a cada resposta do `POST` o app vê a `situacao`:
   - `EM_DESLOCAMENTO`: alerta "Viatura despachada" com som e vibração.
   - `OPERANDO`: "No local".
   - `DISPONIVEL`: atendimento encerrado.

**Limitação:** com o backend atual o terminal **não consegue saber o destino**. O evento `OrdemDeDespachoCriada` não traz coordenadas, a credencial não lê ocorrências e o Agente só lê as próprias. Ver a decisão D1.

## 6. Decisões para a equipe (antes de começar)

| # | Decisão | Opções | Recomendação |
|---|---|---|---|
| D1 | **Destino da ordem no terminal** | (a) Rota pequena no backend autenticada pela credencial de dispositivo, por exemplo `GET /v1/telemetria/ordem-ativa`, devolvendo número da ordem, protocolo, natureza, endereço e coordenadas da ocorrência. (b) Sem backend: o terminal mostra só "Viatura despachada", sem o destino. | **(a)**. É o que o UC02 (passo 8) descreve ("transmitir a ordem de serviço para o terminal da viatura") e está dentro do RF02. Exige atualizar `docs/DOCUMENTACAO_DE_ENGENHARIA.md` e o `mobile/README.md`, que dizem "sem alteração no backend". Quem faz: Gustavo (backend + app), junto com o G2. |
| D2 | **Simulador × celular real** | O simulador move **todas** as viaturas que não estão `INDISPONIVEL`, a cada 1 s. Se a viatura do celular também estiver sendo movida, o backend recusa as posições do celular como retroativas. | Na demonstração do terminal, **desligar o simulador**. Alternativa com backend: o simulador pular viaturas com telemetria recente de dispositivo. |
| D3 | **Segredo da telemetria** | `TELEMETRIA_SEGREDO_DISPOSITIVOS` está vazio no `backend/.env`. Assim toda credencial é recusada (401). | Cada um define um valor no próprio `.env` local (`.env.example` já documenta). |
| D4 | **Supervisor no app** | Hoje cai em "sem acesso". | Mesmo acesso do Operador ao painel (G1–G5). Perito, Escrivão e Cidadão continuam "use o web". |

## 7. Branches, PRs e arquivos compartilhados

- **Branches** a partir da `dev`, uma por entrega, PR pequeno para a `dev`:
  - **Fade:** `feat/mobile-fundacao` (F0), `feat/mobile-painel` (F1–F3), `feat/mobile-despacho-ajustes` (F4+F5), `feat/mobile-local-mapa` (F6), `feat/mobile-filtros` (F7).
  - **Gustavo:** `fix/mobile-devolver-publica` (G1), `feat/mobile-terminal` (G2, com o backend da D1), `fix/mobile-release-local` (G3), `feat/mobile-fila-tempo-real` (G4+G5), `feat/mobile-detalhe` (G6–G8).
- **Arquivos que os dois vão tocar**:
  - `lib/app/di.dart`, `roteador.dart`, `guarda_rotas.dart`;
  - `lib/core/l10n/app_pt.arb` e `app_en.arb`;
  - `test/fakes/container.dart`.

  Regras: cada um adiciona chaves de tradução num bloco com o nome da feature (`"painel..."`, `"terminal..."`), e quem abre PR depois faz rebase na `dev` antes.
- **Ordem sugerida:** o Gustavo começa já por G0, G1 e G3, que não dependem da fundação, enquanto o Fade faz o F0. Depois, F1–F3 e G2 em paralelo → itens P1 → P2.
- **Antes de cada PR:** `cd mobile && dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test`, com testes novos no padrão da skill `mobile-tdd` (fakes em `test/fakes/`, widget test do fluxo em `test/app/fluxos_test.dart`). Conventional Commits em minúsculas e sem acento, como o resto do repositório.

## 8. Pronto quando

- [x] Operador/Supervisor vê as viaturas se moverem no mapa sem atualizar a tela, despacha uma das 3 sugeridas e encerra o atendimento pelo celular.
- [x] Sem sinal há mais de 60 s, a viatura fica amarela e sai da sugestão; o modo lista funciona sem o mapa.
- [x] Um celular configurado como terminal envia a posição, aparece no mapa da Central, recebe o aviso de despacho (e o destino via `GET /v1/telemetria/ordem-ativa`) e muda para "No local" ao chegar.
- [x] A fila do Delegado tem as abas do web, recebe ocorrências novas ao vivo e não oferece "Devolver" para comunicação pública.
- [x] O detalhe mostra integridade da narrativa e apreensões; o Agente anexa e abre PDF.
- [x] O APK de release instala e funciona com o backend local via `adb reverse`.
- [x] `flutter analyze` e `flutter test` verdes; README e ARQUITETURA do mobile atualizados.
