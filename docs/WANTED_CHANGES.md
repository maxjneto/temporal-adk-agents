Mudanças que quero fazer:

1) Retirar a possibilidade de A2A, visto que seria muito difícil criar um ecossistema inteiro de agentes no Temporal.io, o projeto tem um escopo mais simples.
2) Adicionar Queries padrão pra conseguir pegar informações sobre o agente.
3) Criar um novo workflow pra um Conversational Agent, que tem updates que lidam com conversação. Ele recebe prompt através de update, devolve tracking id pra ser usado em polling através de uma query e só será finalizado quando o usuário mandar um signal específico.
4) Separar mixin de guardrail em um pra input guardrail e outro pra output guardrail.
5) Expandir mixin de HITL pra suportar confirmações avançadas e booleanas.
6) Adicionar novos mixins com base em callbacks famosos do ADK:
    6.1) Expanded Agent Results:
        Pattern Overview: Store in the final execution result the entire information of all tool and LLM calls, instead of the latest result.
    6.1) Dynamic State Management
        Pattern Overview: Read from and write to session state within callbacks to make agent behavior context-aware and pass data between steps.
    6.2) Logging and Monitoring
        Pattern Overview: Add detailed logging at specific lifecycle points for observability and debugging (pre and post calls, for example)
    6.3) Caching
        Pattern Overview: Avoid redundant LLM calls or tool executions by caching results.
