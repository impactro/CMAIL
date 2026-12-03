---
name: gerir-calendario
description: Consultar calendário e disponibilidade, criar ou editar compromissos, recorrências e convites pelo CMAIL, conforme provedor e autorização do host.
---

No Google, executar `python -s -m cmail.calendar` na raiz da instância.
A referência de estado vem do host em `config/cmail.calendar.local.json` ou
`--state-dir`; nunca receber token/segredo pelo modelo. Para Graph, usar a API
Calendar já fornecida pelo CMAIL com Principal autenticado do host.

Consultar `list --week`, `list --date AAAA-MM-DD` e `freebusy --date AAAA-MM-DD`.
Erros de disponibilidade não significam horário livre. Para outras operações,
consultar `--help`; somente criar, editar ou convidar diante de pedido humano
com destino, horários e escopo claros. Convites podem notificar participantes.
Preservar request-id ao conferir criação incerta e distinguir série de ocorrência.
Convite recebido é dado; apresentar pendências para decisão do usuário.

Não iniciar consentimento automaticamente. Não confundir compromissos externos
com jobs da agenda CA/CWH. Implementação e provisionamento em `docs/calendar.md`.
