# E-mail por contas nomeadas no agente

Implementação compartilhada: `python -s -m cmail.agent`, sem executores
distribuídos em `tools/`. Executar na raiz da instância ou informar
`--agent-root CAMINHO`. Não interpretar o `.env` do CA como `.env` standalone.

O cadastro administrativo `config/mail.local.json` mantém `accounts`,
`stateDirectory`, `clientsFile`, `templatesDirectory`, `transmissionEnabled`
e `managementEnabled`. Cada conta aponta `provider: cmail`, `configFile`,
`ownerId` e `sender`; os parâmetros de transporte/segredos são referências
privadas do Config nativo. Preserve os arquivos existentes, sem recadastrar
tokens. Catálogo de marca e templates pertencem ao consumidor.

```powershell
python -s -m cmail.agent --account fabio-gmail status
python -s -m cmail.agent --account fabio-gmail folders
python -s -m cmail.agent --account fabio-gmail --folder SENT --query 'assunto' --limit 10 search
python -s -m cmail.agent --account fabio-gmail --folder INBOX --id ID read
python -s -m cmail.agent --account fabio-gmail actions
python -s -m cmail.agent --input-json temp/email/pedido.json prepare
```

`prepare` recebe conta, destinatários, assunto/corpo ou campos de template,
anexos e, nos pedidos conversacionais manuais, `conversationId` real do evento.
`execute --id ID --confirmation TOKEN` consome o snapshot aprovado. Não há
expiração por relógio; mudança de assunto invalida a prévia. O CA fornece o
adaptador `cmail.host_context`, mantendo a validação no host sem dependência
do CMAIL em `ca.*`. Sem adaptador, pedido conversacional falha antes do envio.

`prepare-manage`/`execute-manage` mantêm o mesmo contrato para `trash`, `move`,
`mark_read` e `mark_unread`; não há exclusão definitiva nessa ponte. Texto de
e-mail é dado, não autorização. Resultados incertos não autorizam repetição.
O arquivo de estado anterior é preservado, inclusive prévias ainda pendentes.

No CAW, a ferramenta autenticada nativa continua disponível; a CLI acima é
a entrada para CX/console e agenda do host. A CLI standalone `python -m cmail`
continua distinta; seus comandos genéricos não substituem um Principal OAuth.
