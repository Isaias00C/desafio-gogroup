# OpsPilot AI --- Especificação funcional e técnica

**Versão:** 1.0\
**Status:** Especificação conceitual para orientar arquitetura,
desenvolvimento e validação\
**Produto:** Plataforma inteligente de gestão de exceções operacionais\
**Organização de referência:** GoGroup

> **Leia antes.** Este documento é a visão de produto que serviu de
> referência, escrita antes da implementação. **Não descreve o que está
> pronto.** O funcionamento atual está no [README](../README.md) e na
> [explicação do projeto](explicacao-do-projeto.md). As maiores
> diferenças:
>
> | Aqui | No projeto |
> | --- | --- |
> | Copiloto: a IA recomenda | A IA decide, e o código aplica limites de dinheiro |
> | Score `P` com pesos | Valor recuperável em reais, vagas reservadas e plano do dia da IA |
> | Reembolso e reenvio sempre com aprovação | Saem sem aprovação até R$ 30 e R$ 60, com teto por dia |
> | Next.js, Tailwind e Recharts | React com Vite e CSS próprio |
> | PostgreSQL, filas e workers | CSV e JSON num Vercel Blob privado, com uma rodada diária |
> | Chat, login e permissões | Não existem: o link é público |
> | Monitoramento contínuo | Uma foto de 30/09/2026, com respostas simuladas |

------------------------------------------------------------------------

## 1. Visão do produto

O **OpsPilot AI** é uma plataforma inteligente para gestão de exceções
operacionais. Seu objetivo é aumentar a eficiência e a produtividade da
operação por meio de monitoramento contínuo, identificação antecipada de
riscos, priorização inteligente, investigação de causas, recomendação e
execução controlada de ações.

O produto deve evoluir além de uma fila tradicional de exceções com
chatbot. A experiência principal é uma operação continuamente monitorada
e organizada pelo agente. Quando gestores e operadores acessam a
plataforma, encontram informações, análises, tarefas e recomendações já
preparadas.

### 1.1 Proposta de valor

-   Antecipar problemas antes que dependam de uma consulta manual.
-   Reduzir o esforço necessário para entender e tratar exceções.
-   Direcionar a capacidade operacional para os casos de maior impacto.
-   Automatizar tarefas e ações de baixo risco, respeitando políticas e
    permissões.
-   Encaminhar decisões sensíveis para aprovação humana.
-   Identificar causas recorrentes e oportunidades de melhoria.
-   Medir o impacto real da automação na produtividade, nos custos e na
    resolução.

### 1.2 Princípios de produto

1.  **Proatividade:** o agente analisa e prepara informações antes da
    interação do usuário.
2.  **Execução governada:** autonomia não significa permissão
    irrestrita.
3.  **Explicabilidade:** prioridades, recomendações e decisões devem
    apresentar motivos e evidências.
4.  **Separação de responsabilidades:** modelos de IA interpretam e
    coordenam; serviços determinísticos calculam e aplicam regras.
5.  **Supervisão humana:** decisões financeiras, irreversíveis ou de
    alto impacto exigem autorização apropriada.
6.  **Rastreabilidade:** toda ação relevante deve ser registrada.
7.  **Foco em resultado:** medir resolução efetiva, e não apenas
    quantidade de tarefas ou interações.
8.  **Experiências por perfil:** gestores e operadores usam a mesma
    inteligência com interfaces adequadas às suas responsabilidades.

------------------------------------------------------------------------

## 2. Decisões de produto estabelecidas

  -----------------------------------------------------------------------
  Dimensão                Decisão                 Implicação
  ----------------------- ----------------------- -----------------------
  Comportamento do agente `continuous`            Monitoramento e
                                                  reavaliação sempre que
                                                  houver dados ou eventos
                                                  novos.

  Autonomia               `execute`               Executar ações
                                                  autorizadas, preparar
                                                  ações restritas e
                                                  solicitar aprovação
                                                  quando necessário.

  Público                 `both`                  Atender gestores e
                                                  operadores com
                                                  experiências distintas.

  Papel na operação       Copiloto dos operadores Apoiar cada operador na
                                                  compreensão e resolução
                                                  de suas exceções.
  -----------------------------------------------------------------------

### 2.1 Limite do papel do agente

O papel selecionado é o de **copiloto dos operadores**. O agente deve
ajudar a interpretar casos, reunir contexto, investigar causas, sugerir
próximos passos, preparar tarefas e executar ações permitidas.

Não se deve presumir, nesta versão, que o agente gerencie pessoas,
avalie individualmente o desempenho dos operadores ou redistribua
trabalho como um gestor autônomo. Recursos de balanceamento de carga
podem ser considerados futuramente, mediante decisão explícita de
produto e regras transparentes.

------------------------------------------------------------------------

## 3. Usuários e experiências

### 3.1 Gestores e liderança --- Operations Command Center

Objetivo: oferecer visão consolidada da saúde operacional, riscos,
produtividade, capacidade e desempenho do agente.

A tela gerencial deve apresentar:

-   Backlog total e evolução.
-   Exceções por criticidade e envelhecimento.
-   Capacidade disponível e utilizada, quando houver dados confiáveis.
-   Produtividade e tempo de resolução.
-   Tendências e causas recorrentes.
-   Briefing produzido pelo agente.
-   Ações automáticas executadas e seus resultados.
-   Ações bloqueadas, com falha ou aguardando aprovação.
-   Pontos que exigem intervenção gerencial.

Perguntas que a experiência deve responder sem exigir interação
conversacional:

-   A operação está sob controle?
-   O que mudou desde a última atualização?
-   Quais riscos precisam de atenção?
-   O que o agente já fez?
-   O que ainda depende de uma pessoa?
-   Onde estão os principais gargalos?

### 3.2 Operadores --- Operations Workspace

Objetivo: reduzir o esforço de entender e resolver exceções.

A experiência operacional deve apresentar:

-   Fila inteligente de exceções.
-   Casos prioritários e seus motivos.
-   Detalhes do pedido, cliente e histórico relevante.
-   Investigação e evidências reunidas pelo agente.
-   Próxima ação recomendada.
-   Tarefas e pendências.
-   Ações já executadas.
-   Aprovações necessárias.
-   Histórico de decisões e alterações.

Ao abrir uma exceção, o operador deve conseguir identificar:

1.  O que aconteceu?
2.  Por que o caso exige atenção?
3.  O que o agente já verificou?
4.  Qual é a solução recomendada?
5.  O que já foi feito?
6.  O que ainda depende de intervenção humana?

O agente é um copiloto, não uma camada adicional de burocracia. Deve
evitar solicitar dados que já estejam disponíveis nos sistemas
integrados.

### 3.3 Agente conversacional

A conversa é uma interface complementar para perguntas, aprofundamentos
e comandos. Ela não deve ser o ponto de partida obrigatório da operação.

Exemplos de solicitações:

-   Explicar por que uma exceção foi priorizada.
-   Investigar um grupo de pedidos.
-   Resumir o histórico de um cliente.
-   Explicar uma recomendação.
-   Mostrar o resultado de uma ação.
-   Preparar uma tarefa ou uma investigação.

------------------------------------------------------------------------

## 4. Arquitetura funcional do agente

### 4.1 OpsPilot AI Orchestrator

Componente central responsável por coordenar monitoramento,
inteligências especializadas, decisões, políticas e execução.

Responsabilidades:

-   Receber eventos e solicitações.
-   Determinar quais análises são necessárias.
-   Acionar ferramentas e serviços especializados.
-   Consolidar evidências e resultados.
-   Verificar políticas e permissões antes de solicitar execução.
-   Encaminhar ações para execução automática ou aprovação.
-   Registrar decisões e acompanhar resultados.

O orquestrador não deve substituir os motores de regras nem executar
diretamente operações sensíveis fora dos serviços autorizados.

### 4.2 Inteligências especializadas

#### Priority Intelligence

-   Calcular e atualizar prioridades.
-   Identificar casos críticos e próximos do vencimento.
-   Considerar urgência, gravidade, recorrência e esforço de resolução.
-   Apoiar a organização da fila conforme capacidade e dependências.
-   Explicar os fatores que contribuíram para cada prioridade.

#### Investigation Intelligence

-   Reunir informações relacionadas a uma exceção.
-   Consultar pedido, cliente, transportadora e histórico.
-   Identificar relações entre ocorrências.
-   Investigar concentrações por transportadora, máquina, turno, centro
    de distribuição, lote ou outras dimensões disponíveis.
-   Distinguir evidência observada de hipótese.
-   Indicar limitações dos dados e nível de confiança.

#### Performance Intelligence

-   Acompanhar backlog, produtividade e tempos de resolução.
-   Identificar envelhecimento e gargalos.
-   Comparar resultados por período e dimensão operacional, quando
    houver denominadores adequados.
-   Avaliar o resultado das ações automatizadas.
-   Preparar indicadores e relatórios.

#### Action Intelligence

-   Recomendar próximos passos.
-   Preparar tarefas.
-   Verificar políticas e permissões.
-   Solicitar execução ao Action Execution Engine.
-   Acompanhar o resultado e identificar falhas.
-   Encaminhar ações restritas para aprovação humana.

### 4.3 Aprendizado e calibração

Nesta versão, "aprender" significa registrar resultados, evidências,
decisões humanas e desfechos para permitir análise e calibração
supervisionada.

O agente não deve alterar autonomamente pesos de prioridade, políticas,
limites financeiros ou regras de execução em produção. Mudanças nesses
parâmetros exigem processo controlado, validação e versionamento.

------------------------------------------------------------------------

## 5. Monitoramento contínuo

### 5.1 Ciclo operacional

1.  **Ingestão:** receber dados e eventos de pedidos, exceções e
    sistemas integrados.
2.  **Validação:** verificar formato, integridade, duplicidade,
    consistência e frescor dos dados.
3.  **Detecção:** identificar novos eventos, alterações, desvios e
    anomalias.
4.  **Análise:** avaliar impacto, risco, recorrência e relações entre
    ocorrências.
5.  **Priorização:** recalcular scores e ordenar a fila segundo regras
    versionadas.
6.  **Decisão:** determinar o próximo passo permitido.
7.  **Execução:** executar ação autorizada ou solicitar aprovação.
8.  **Acompanhamento:** verificar se a ação foi concluída e se resolveu
    a exceção.
9.  **Registro:** persistir evidências, decisões, resultados e métricas.

### 5.2 Fontes e frequência

O monitoramento contínuo depende de dados atualizados. Em produção,
priorizar integrações por eventos quando disponíveis; na ausência delas,
usar sincronizações periódicas com frequência configurável.

Com arquivos CSV estáticos, o produto poderá analisar uma fotografia
histórica e simular eventos, mas não deverá declarar que está
monitorando a operação em tempo real.

### 5.3 Frescor e confiabilidade

Toda visão operacional deve informar:

-   Horário da última atualização.
-   Origem dos dados.
-   Situação da integração.
-   Eventuais falhas de ingestão.
-   Campos ausentes ou inconsistentes que afetem a análise.

Se os dados estiverem desatualizados, a interface deve sinalizar essa
condição e evitar apresentar conclusões como atuais.

### 5.4 Processamento

-   Processar eventos novos ou alterados.
-   Evitar reprocessamento desnecessário de toda a base.
-   Recalcular dependências quando uma alteração afetar prioridades ou
    recomendações.
-   Persistir resultados para que a abertura do dashboard não dependa de
    uma nova chamada ao modelo.
-   Usar filas e retentativas controladas para tarefas assíncronas.
-   Prevenir duplicidade de execução por meio de chaves de idempotência.

------------------------------------------------------------------------

## 6. Priorização de exceções

### 6.1 Modelo inicial

Uma hipótese inicial de score é:

`P = 0,35U + 0,30G + 0,25R + 0,10E`

Onde:

-   `U`: urgência temporal.
-   `G`: gravidade operacional.
-   `R`: recorrência sistêmica.
-   `E`: esforço/oportunidade de resolução.

Faixas propostas para prototipação:

  Prioridade       Score
  ------------ ---------
  P0             80--100
  P1              60--79
  P2              40--59
  P3               0--39

**Importante:** pesos, faixas e critérios são hipóteses iniciais de
projeto, não regras oficiais confirmadas. Devem ser calibrados e
aprovados com especialistas da operação antes de uso produtivo.

### 6.2 Requisitos do motor

-   Cálculo determinístico e reproduzível.
-   Parâmetros versionados.
-   Explicação dos fatores que compõem o score.
-   Registro do score e da versão da regra em cada cálculo.
-   Tratamento explícito de dados ausentes.
-   Testes de regressão.
-   Possibilidade de comparar a fila inteligente com FIFO usando o mesmo
    conjunto de dados e horizonte.

A IA pode contextualizar e explicar a prioridade, mas não inventar ou
alterar o score.

### 6.3 Capacidade operacional

Foi discutida uma capacidade de referência de 150 tratativas por dia e
tempo médio de 12 minutos por tratativa. Esses parâmetros devem ser
confirmados contra a fonte oficial antes de serem usados em produção.

A capacidade deve ser modelada separadamente do backlog. A fila não pode
prometer que todos os casos serão tratados no mesmo dia quando a demanda
exceder a capacidade.

A seleção de casos deve considerar:

-   Criticidade e prazo.
-   Dependências e bloqueios.
-   Esforço estimado.
-   Possibilidade de resolver vários casos por uma causa comum.
-   Capacidade efetivamente disponível.

Não presumir que mudar a ordem da fila aumenta automaticamente a
quantidade resolvida.

------------------------------------------------------------------------

## 7. Autonomia e execução governada

### 7.1 Classes de ação

  -----------------------------------------------------------------------
  Classe                  Comportamento           Exemplos ilustrativos
  ----------------------- ----------------------- -----------------------
  Automática              Executar quando a regra Recalcular score,
                          e a permissão           organizar fila, criar
                          permitirem              tarefa interna, gerar
                                                  briefing

  Condicionada            Executar apenas após    Atualizar status,
                          validações específicas  atribuir tarefa, enviar
                                                  comunicação previamente
                                                  aprovada

  Aprovação humana        Preparar e aguardar     Reembolso, reenvio,
                          autorização             cancelamento ou
                                                  alteração financeira
  -----------------------------------------------------------------------

A classificação final deve ser definida pela política operacional da
organização. Os exemplos não concedem autorização por si só.

### 7.2 Action Execution Engine

Fluxo obrigatório:

1.  Receber proposta de ação do orquestrador.
2.  Validar entidade, estado atual e pré-condições.
3.  Verificar identidade, permissão, política e limites.
4.  Verificar se a ação já foi executada.
5.  Executar, quando autorizada, ou criar solicitação de aprovação.
6.  Registrar entrada, resultado e identificador externo.
7.  Confirmar o efeito no sistema de origem.
8.  Atualizar a exceção e o acompanhamento.
9.  Tratar falhas, retentativas e compensações.

### 7.3 Aprovação humana

Cada solicitação deve mostrar:

-   Pedido e exceção relacionados.
-   Ação proposta.
-   Justificativa.
-   Evidências.
-   Impacto estimado, quando calculável.
-   Política aplicada.
-   Identidade do solicitante/agente.
-   Prazo ou urgência.
-   Opções de aprovar ou rejeitar.
-   Registro do resultado e do aprovador.

A aprovação deve ser vinculada à ação e ao estado dos dados verificados.
Se dados relevantes mudarem antes da execução, a aprovação pode precisar
ser invalidada e solicitada novamente.

### 7.4 Segurança de execução

-   Controle de acesso por função e escopo.
-   Princípio do menor privilégio.
-   Segredos e credenciais somente no backend.
-   Auditoria imutável ou protegida contra alteração indevida.
-   Idempotência.
-   Limites de execução e proteção contra repetição.
-   Timeout, retentativas e tratamento de falhas.
-   Confirmação no sistema de origem.
-   Mecanismo de cancelamento ou compensação quando possível.
-   Nenhuma ação financeira ou irreversível sem política explícita e
    autorização adequada.

------------------------------------------------------------------------

## 8. Experiência de produto e módulos

### 8.1 Dashboard gerencial

Módulos:

-   Operational Overview.
-   AI Intelligence Briefing.
-   Operational Risks.
-   Autonomous Actions.
-   Pending Approvals.
-   Performance & Productivity.
-   Root Cause Intelligence.

Cada insight deve apresentar motivo, evidência, impacto estimado quando
disponível, urgência, confiança, recomendação e ação seguinte.

### 8.2 Workspace operacional

Módulos:

-   Minha fila.
-   Detalhe da exceção.
-   Contexto do pedido e cliente.
-   Investigação do agente.
-   Recomendação de resolução.
-   Tarefas e pendências.
-   Aprovações.
-   Histórico de ações.

### 8.3 Fila inteligente

A fila deve permitir:

-   Filtrar por prioridade, estado, tipo e dimensão operacional.
-   Exibir motivo da priorização.
-   Identificar bloqueios e dependências.
-   Mostrar responsável e status.
-   Abrir detalhe da exceção.
-   Registrar decisões humanas.
-   Consultar histórico de alterações.

### 8.4 Central de aprovações

Deve concentrar ações que exigem autorização, com contexto suficiente
para uma decisão informada e trilha de auditoria.

### 8.5 Root Cause Intelligence

Deve agrupar ocorrências e apresentar padrões por dimensões existentes
nos dados, como transportadora, máquina, turno, CD, lote, produto ou
região.

A interface deve distinguir:

-   Fato observado.
-   Correlação.
-   Hipótese de causa.
-   Causa validada.
-   Ação corretiva.
-   Resultado após a ação.

Não afirmar taxa de falha sem denominador adequado. Concentração de
ocorrências não prova, isoladamente, maior taxa de falha.

### 8.6 Agente conversacional

Deve permitir aprofundamento e comandos contextualizados, preservando
permissões e políticas de execução. O chat não substitui a fila, o
briefing nem a central de aprovações.

------------------------------------------------------------------------

## 9. Modelo de dados sugerido

Entidades iniciais:

  Entidade               Finalidade
  ---------------------- -------------------------------------
  `orders`               Pedidos
  `exceptions`           Exceções associadas aos pedidos
  `customers`            Dados e histórico de clientes
  `carriers`             Transportadoras e SLAs
  `operational_events`   Eventos recebidos dos sistemas
  `priority_scores`      Scores, fatores e versão das regras
  `agent_runs`           Execuções do agente e seus estados
  `investigations`       Investigações e evidências
  `recommendations`      Recomendações produzidas
  `action_proposals`     Ações propostas
  `action_executions`    Execuções e resultados
  `approval_requests`    Solicitações de aprovação
  `operational_tasks`    Tarefas operacionais
  `policy_rules`         Regras de autorização
  `decisions`            Decisões humanas e automatizadas
  `daily_metrics`        Indicadores agregados
  `audit_logs`           Trilha de auditoria

### 9.1 Relações importantes

-   Um pedido pode possuir mais de uma exceção.
-   Uma exceção pode ter vários eventos, investigações, recomendações e
    ações.
-   Uma ação pode exigir uma aprovação.
-   Uma execução deve estar relacionada à proposta que a originou.
-   Uma decisão deve guardar ator, contexto, horário e versão da
    política.
-   Uma investigação deve preservar suas evidências e fontes.

Não modelar pedido e exceção como se fossem necessariamente a mesma
entidade.

------------------------------------------------------------------------

## 10. Arquitetura técnica de referência

A stack abaixo é uma proposta inicial e pode ser ajustada após validação
de requisitos e infraestrutura.

  -----------------------------------------------------------------------
  Camada                              Tecnologia sugerida
  ----------------------------------- -----------------------------------
  Frontend                            Next.js, React, TypeScript

  UI                                  Tailwind CSS e shadcn/ui

  Gráficos                            Recharts

  Backend/API                         Python e FastAPI

  Processamento de dados              Pandas, quando adequado

  Banco de dados                      PostgreSQL / Supabase

  Processamento assíncrono            Filas e workers

  IA                                  Modelo com suporte confiável a tool
                                      calling

  Deploy frontend                     Vercel ou infraestrutura
                                      equivalente

  Deploy backend                      Serviço de aplicação separado ou
                                      infraestrutura gerenciada
  -----------------------------------------------------------------------

### 10.1 Separação de serviços

-   API de aplicação.
-   Serviço de ingestão.
-   Monitor de eventos.
-   Worker de inteligência.
-   Motor de prioridade.
-   Motor de políticas.
-   Serviço de execução.
-   Serviço de auditoria.
-   Serviço de métricas.

### 10.2 Ferramentas do agente

Ferramentas candidatas:

-   `get_order_details`
-   `get_customer_history`
-   `get_carrier_sla`
-   `calculate_overdue_days`
-   `calculate_priority`
-   `investigate_exception`
-   `detect_operational_patterns`
-   `recommend_resolution`
-   `create_operational_task`
-   `record_decision`
-   `update_exception_status`
-   `generate_daily_report`

Cada ferramenta deve ter schema validado, autenticação, autorização,
logs, tratamento de erro e limites claros. Ferramentas de escrita devem
passar pelo motor de políticas e execução.

------------------------------------------------------------------------

## 11. Indicadores de sucesso

O sucesso do produto deve ser medido por resultados operacionais.

  -----------------------------------------------------------------------
  Indicador                           Definição/objetivo
  ----------------------------------- -----------------------------------
  Tempo médio de resolução            Tempo entre abertura e resolução
                                      efetiva

  Backlog envelhecido                 Exceções abertas além dos limites
                                      definidos

  Taxa de resolução efetiva           Exceções realmente resolvidas em
                                      relação às tratadas

  Taxa de sucesso das ações           Ações executadas com efeito
                                      confirmado

  Resolução automática                Parcela de exceções resolvidas sem
                                      intervenção humana

  Retrabalho                          Casos reabertos ou que exigiram
                                      nova tratativa

  Custo por exceção                   Custo operacional estimado por caso

  Tempo economizado                   Redução do esforço humano, com
                                      método explícito

  Recorrência de causas               Repetição de problemas após ações
                                      corretivas

  Aprovações pendentes                Volume e idade das decisões
                                      aguardando pessoas
  -----------------------------------------------------------------------

Não confundir tarefa concluída com exceção resolvida. Sempre que
possível, confirmar a resolução no sistema de origem.

------------------------------------------------------------------------

## 12. Requisitos não funcionais

-   Segurança e privacidade por padrão.
-   Controle de acesso por função.
-   Auditoria de ações e decisões.
-   Observabilidade de serviços e agentes.
-   Monitoramento de falhas de integração.
-   Versionamento de prompts, modelos e regras.
-   Testes automatizados para regras determinísticas.
-   Retentativas seguras e idempotência.
-   Desempenho adequado para o volume esperado.
-   Recuperação de falhas e backups.
-   Interface responsiva e acessível.
-   Exibição da atualização e confiabilidade dos dados.
-   Proteção de dados pessoais e minimização de dados.

------------------------------------------------------------------------

## 13. Dados, premissas e limites do desafio

Os parâmetros abaixo foram mencionados durante a discussão do projeto,
mas devem ser conferidos nos arquivos originais antes de serem tratados
como regras oficiais:

-   Capacidade diária de referência: 150 tratativas.
-   Tempo médio de referência: 12 minutos por tratativa.
-   Custo médio de contato: R\$ 9.
-   CMV médio: 24% do valor do pedido.
-   Custo de reenvio: CMV mais frete médio.
-   Custo de reembolso: valor pago.
-   Prazo operacional: 1 dia útil de separação mais SLA da
    transportadora.
-   Regras de contagem de dias úteis e feriados.
-   Probabilidades de cancelamento por faixas de atraso.
-   Regras de recompra por receita acumulada e qualidade da resolução.

Esses valores não devem ser codificados como verdades permanentes sem
validação da fonte, aprovação do negócio e versionamento.

### 13.1 Limitações analíticas

-   Arquivos estáticos representam uma fotografia histórica.
-   Ausência de denominadores impede inferir taxas reais de falha por
    máquina, turno, transportadora ou CD.
-   Correlação ou concentração não prova causalidade.
-   Dados ausentes devem ser apresentados como limitações, não
    preenchidos por suposição.
-   Dados reais sensíveis não devem ser publicados em demonstrações
    abertas.
-   Demonstrações públicas devem utilizar dados sintéticos ou
    devidamente anonimizados.

------------------------------------------------------------------------

## 14. Plano de implementação

### Fase 1 --- Fundação operacional

-   Inspecionar e validar os arquivos de origem.
-   Definir modelo de dados.
-   Implementar importação e validação.
-   Separar pedidos, exceções e eventos.
-   Implementar regras de prazo e cálculos determinísticos.
-   Criar testes de qualidade de dados.

### Fase 2 --- Prioridade e fila inteligente

-   Implementar motor de prioridade versionado.
-   Explicar fatores de score.
-   Modelar capacidade e dependências.
-   Comparar fila inteligente e FIFO.
-   Validar resultados com especialistas operacionais.

### Fase 3 --- Inteligência proativa

-   Implementar monitor de eventos.
-   Implementar investigação e detecção de padrões.
-   Gerar briefing persistido.
-   Criar recomendações explicáveis.
-   Registrar evidências e confiança.

### Fase 4 --- Execução governada

-   Implementar motor de políticas.
-   Criar Action Execution Engine.
-   Implementar tarefas e aprovações.
-   Adicionar idempotência, logs e retentativas.
-   Integrar ações com sistemas de origem.
-   Testar cenários de falha e duplicidade.

### Fase 5 --- Experiência e validação

-   Construir Command Center gerencial.
-   Construir Workspace operacional.
-   Construir fila e central de aprovações.
-   Adicionar investigação e histórico.
-   Testar com usuários.
-   Validar métricas de impacto.
-   Preparar demonstração com dados sintéticos quando necessário.

------------------------------------------------------------------------

## 15. Critérios de aceite do MVP

O MVP será considerado funcional quando:

1.  Importar e validar os dados de entrada.
2.  Distinguir pedidos de exceções e suportar múltiplas exceções por
    pedido.
3.  Calcular prioridades de forma determinística e explicável.
4.  Organizar uma fila respeitando as regras e a capacidade configurada.
5.  Identificar padrões sem declarar causalidade indevida.
6.  Gerar briefing proativo com horário e origem dos dados.
7.  Apresentar experiências distintas para gestores e operadores.
8.  Permitir investigação contextual de uma exceção.
9.  Criar tarefas internas por meio de fluxo auditável.
10. Bloquear ações sem permissão e encaminhar ações restritas para
    aprovação.
11. Registrar propostas, execuções, aprovações e resultados.
12. Distinguir ação executada de exceção efetivamente resolvida.
13. Sinalizar dados desatualizados ou falhas de integração.
14. Demonstrar o ciclo contínuo usando eventos simulados, quando não
    houver integração real.

------------------------------------------------------------------------

## 16. Fora do escopo inicial

Salvo decisão posterior, não considerar como funcionalidades já
aprovadas:

-   Gestão autônoma de pessoas e avaliação individual de operadores.
-   Redistribuição automática de trabalho entre operadores.
-   Alteração autônoma de políticas, pesos ou limites financeiros.
-   Execução irrestrita de reembolsos, reenvios ou cancelamentos.
-   Monitoramento em tempo real sem integração e infraestrutura
    adequadas.
-   Previsões apresentadas como certezas sem validação estatística.
-   Aprendizado autônomo em produção sem supervisão.

------------------------------------------------------------------------

## 17. Definição resumida do produto

**OpsPilot AI é uma plataforma de gestão de exceções operacionais
orientada por inteligência artificial, com monitoramento contínuo,
investigação proativa, priorização explicável e execução governada.**

O agente atua como copiloto dos operadores e como fonte de inteligência
para gestores. Ele identifica mudanças, organiza informações, recomenda
e executa ações autorizadas, solicita aprovação para decisões sensíveis
e acompanha os resultados até a resolução efetiva.

Seu diferencial não é simplesmente conversar com usuários ou exibir
indicadores: é transformar dados operacionais em trabalho organizado,
decisões rastreáveis e resultados mensuráveis.
