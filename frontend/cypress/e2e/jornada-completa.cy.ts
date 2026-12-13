/// <reference types="cypress" />

/**
 * Jornada ponta a ponta do MVP pelo navegador (RF01 → RF04 → RF02):
 * o cidadão comunica o fato no canal público, a delegada valida e o operador
 * despacha a viatura mais próxima. Os três passos compartilham a mesma
 * ocorrência, por isso rodam em sequência dentro de um único `describe`.
 *
 * Pré-requisito: backend (:8000) e frontend (:3000) com o seed (`npm run e2e:db`).
 */

const PROTOCOLO = /^SGOPI-\d{4}-\d{6}$/;
const DESPACHO_AUTORIDADE = 'Comunicação do cidadão conferida; fato típico e narrativa suficiente.';

const CIDADAO = {
  nome: 'Joana Cidadã de Teste',
  cpf: '52998224725', // CPF válido (dígitos verificadores corretos)
  email: 'joana.e2e@example.com',
  telefone: '55999998888',
  endereco: 'Rua dos Andradas, 120 — Alegrete/RS',
  latitude: '-29.7840',
  longitude: '-55.7930',
  relato: 'Bicicleta furtada da garagem do prédio durante a madrugada, cadeado rompido.',
};

interface ViaturaSugerida {
  viatura: { id: string; prefixo: string };
  distancia_km: number;
}

/** Estado compartilhado entre as etapas da jornada (mesma ocorrência). */
const jornada = { ocorrenciaId: '', protocolo: '', codigo: '' };

/** Lê o status no backend. A URL é montada na execução do comando, depois que o id foi capturado. */
function statusPelaApi(): Cypress.Chainable<string> {
  return cy
    .then(() => cy.apiComo('delegado', 'GET', `/v1/ocorrencias/${jornada.ocorrenciaId}`))
    .then((r) => (r as Cypress.Response<{ status: string }>).body.status);
}

/** Consulta pública (protocolo + código secreto), como o cidadão faria. */
function consultarComoCidadao(statusEsperado: string) {
  cy.visit('/consulta', {
    onBeforeLoad(win) {
      win.localStorage.setItem('sgopi.idioma', 'pt');
    },
  });
  cy.get('main form input').eq(0).type(jornada.protocolo);
  cy.get('main form input').eq(1).type(jornada.codigo);
  cy.contains('button[type="submit"]', 'Consultar').click();
  cy.contains(statusEsperado).should('be.visible');
}

function preencherFormularioCidadao() {
  cy.get('#campo-nome').type(CIDADAO.nome);
  cy.get('#campo-documento').type(CIDADAO.cpf);
  cy.get('#campo-email').type(CIDADAO.email);
  cy.get('#campo-telefone').type(CIDADAO.telefone);
  cy.get('form.form textarea').type(CIDADAO.relato);
  cy.contains('fieldset', 'Localização').find('input[type="text"]').type(CIDADAO.endereco);
  cy.get('.seletor-coordenada input[type="number"]').eq(0).clear().type(CIDADAO.latitude);
  cy.get('.seletor-coordenada input[type="number"]').eq(1).clear().type(CIDADAO.longitude);
  cy.get('#declaracao-maioridade-check').click().should('have.attr', 'aria-checked', 'true');
}

describe('Jornada completa — cidadão → delegada → operador', () => {
  before(() => {
    // Viaturas presas em ordens de rodadas anteriores não podem ser sugeridas.
    cy.limparOrdensAtivas();
  });

  it('1. o cidadão preenche o formulário público e recebe o protocolo', () => {
    cy.intercept('POST', '/v1/ocorrencias/publico').as('registroPublico');
    cy.visit('/registrar-cidadao', {
      onBeforeLoad(win) {
        win.localStorage.setItem('sgopi.idioma', 'pt');
      },
    });
    preencherFormularioCidadao();
    cy.contains('button[type="submit"]', 'Confirmar e Transmitir').should('be.enabled').click();

    cy.wait('@registroPublico').then(({ response }) => {
      expect(response?.statusCode, 'registro público').to.eq(201);
      const corpo = response?.body as { ocorrencia_id: string; numero_protocolo: string; codigo_acompanhamento: string };
      expect(corpo.numero_protocolo).to.match(PROTOCOLO);
      jornada.ocorrenciaId = corpo.ocorrencia_id;
      jornada.protocolo = corpo.numero_protocolo;
      jornada.codigo = corpo.codigo_acompanhamento;
    });

    // O recibo exibe o protocolo e o código de acompanhamento devolvidos pela API.
    cy.get('.protocolo-banner .protocolo-codigo').first().should(($el) => {
      expect($el.text().trim()).to.eq(jornada.protocolo);
    });
    cy.get('#codigo-acompanhamento').should(($el) => {
      expect($el.text().trim()).to.eq(jornada.codigo);
    });

    // Acompanhamento pelo próprio recibo: entra na triagem aguardando o delegado.
    cy.contains('button', 'Consultar Tramitação').click();
    cy.url().should('include', '/consulta');
    cy.contains('Aguardando revisão').should('be.visible');
    statusPelaApi().should('eq', 'AGUARDANDO_REVISAO');
  });

  it('2. a delegada aprova a ocorrência e o status passa a Validada', () => {
    cy.intercept('POST', `/v1/ocorrencias/${jornada.ocorrenciaId}/validar`).as('validar');
    cy.login('delegado', '/fila');
    cy.contains('.lista.clicavel li', jornada.protocolo).should('contain.text', 'Aguardando revisão').click();
    cy.get('.detalhe').should('contain.text', jornada.protocolo);

    cy.get('#justificativa-revisao').type(DESPACHO_AUTORIDADE);
    cy.contains('button', 'Validar').click();
    cy.wait('@validar').its('response.statusCode').should('eq', 200);

    cy.contains('.toast', 'validada', { matchCase: false }).should('be.visible');
    cy.get('.detalhe').should('contain.text', 'Validada');
    cy.get('.historico').should('contain.text', DESPACHO_AUTORIDADE);
    cy.contains('.lista.clicavel li', jornada.protocolo).should('not.exist');

    statusPelaApi().should('eq', 'VALIDADA');
    consultarComoCidadao('Validada');
  });

  it('3. o operador despacha a viatura mais próxima e a ocorrência entra em atendimento', () => {
    // Liga o simulador (idempotente) para que as viaturas tenham posição GPS recente.
    cy.apiComo('operador', 'POST', '/v1/simulador/ligar');
    // eslint-disable-next-line cypress/no-unnecessary-waiting
    cy.wait(3000);

    cy.intercept('GET', `/v1/ocorrencias/${jornada.ocorrenciaId}/sugestoes-viaturas`).as('sugestoes');
    cy.intercept('POST', '/v1/despachos').as('despacho');
    cy.login('operador', '/painel');
    cy.contains('.lista.clicavel li', jornada.protocolo).click();
    cy.contains('section.card h3', `Despachar ${jornada.protocolo}`).should('be.visible');

    cy.wait('@sugestoes').then(({ response }) => {
      const sugestoes = (response?.body as { sugestoes: ViaturaSugerida[] }).sugestoes;
      expect(sugestoes.length, 'viaturas elegíveis (rode npm run e2e:db se vazio)').to.be.greaterThan(0);
      const distancias = sugestoes.map((s) => s.distancia_km);
      expect(distancias, 'sugestões ordenadas da mais próxima para a mais distante')
        .to.deep.eq([...distancias].sort((a, b) => a - b));
      const maisProxima = sugestoes[0].viatura;

      cy.contains('h3', 'Despachar').closest('section').find('.lista li').first()
        .should('contain.text', '#1')
        .and('contain.text', maisProxima.prefixo)
        .contains('button', 'Despachar')
        .click();

      cy.wait('@despacho').then((despacho) => {
        expect(despacho.response?.statusCode, 'ordem de despacho').to.eq(201);
        expect(despacho.request.body.viatura_id, 'viatura despachada').to.eq(maisProxima.id);
      });
      cy.contains('.toast', 'Ordem de despacho').should('be.visible');
      cy.contains('.lista.clicavel li', jornada.protocolo).should('contain.text', 'Em atendimento');

      cy.apiComo('operador', 'GET', '/v1/despachos?somente_ativas=true').then((r) => {
        const ordens = r.body as { ocorrencia_id: string; viatura_id: string }[];
        const ordem = ordens.find((o) => o.ocorrencia_id === jornada.ocorrenciaId);
        expect(ordem?.viatura_id, 'ordem ativa com a viatura mais próxima').to.eq(maisProxima.id);
      });
    });

    statusPelaApi().should('eq', 'EM_ATENDIMENTO');
    consultarComoCidadao('Em atendimento');
  });

  after(() => {
    // Devolve a viatura à frota para não contaminar as demais specs.
    cy.limparOrdensAtivas();
  });
});
