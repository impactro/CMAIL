# Calendário no CMAIL

O CMAIL reúne e-mail e calendário como capacidades independentes. Ter Gmail
autorizado não concede Calendar. Uma instalação pode usar somente uma das
capacidades ou ambas, com credenciais e estados separados, sem Webmail obrigatório.

## Google

`python -s -m cmail.calendar` incorpora a implementação evoluída no FSND,
originada em `impactro/CAgents`, `tools/ACAL.py`, revisão `16343a4`.
Inclui consulta paginada, disponibilidade, eventos, recorrências e convites.
Instalar `crania-cmail[calendar]` no Python do host.

O host fornece `--state-dir DIRETORIO_PRIVADO` antes da operação, ou um
`config/cmail.calendar.local.json` com `stateDirectory`, `calendarId` e
`timeZone`. Esse arquivo contém referências, nunca tokens. Diretório recomendado
para novas instalações: `security/cmail/calendar/google` na instância.
Migrações podem continuar apontando o estado privado existente, sem novo OAuth.

```powershell
python -s -m cmail.calendar --state-dir 'CAMINHO_PRIVADO' status
python -s -m cmail.calendar --state-dir 'CAMINHO_PRIVADO' list --week
python -s -m cmail.calendar --state-dir 'CAMINHO_PRIVADO' freebusy --date 2026-12-04
```

`auth --client-file CAMINHO --expected-email EMAIL` é somente uma ação explícita
do operador. O cliente OAuth pode ser diferente do Gmail. O token existente
`google-calendar.dpapi` permanece protegido por DPAPI CurrentUser; não se copia
entre máquinas/usuários. Não importar tokens de JSON abertos do ACAL legado.

As opções de `create`, `edit`, `invite` e `pending-invites` estão em `--help`.
Para gerar Google Meet, acrescente `--meet` ao `create` ou execute
`python -s -m cmail.calendar edit ID_DO_EVENTO --meet`. A edição preserva
horário e título; uma sala existente ou solicitação pendente é reutilizada.
O retorno inclui `meet_url` e `conference_status`: `pending` exige consultar
`get ID_DO_EVENTO`, sem recriar; `failure` deve ser informado sem repetição
automática. Não afirmar que há link enquanto `meet_url` estiver vazio.
Gerar Meet não envia convite: `--invite`/`invite` continuam ações explícitas.
Em eventos com convidados, `edit ID --meet` permite somente adicionar a sala,
preservando participantes e sem enviar notificações (`sendUpdates=none`). Outras
edições desses eventos continuam pelo Google Agenda. Não altera OAuth, escopos
nem a autorização de e-mail.
Contrato: [conferências da API Google Calendar](https://developers.google.com/workspace/calendar/api/guides/create-events#add_video_and_phone_conferences).

Escritas exigem pedido humano definido; a CLI é ferramenta do operador/host,
não uma autorização implícita. Criação usa request-id estável; repetição com
conteúdo divergente é recusada. Edição usa ETag. Convites notificam convidados.
Somente ler dados ou testar o pacote nunca autoriza criar evento real.

## Microsoft

O provedor Graph existente, desde setembro/2026, é reutilizado por
`CmailApi.calendars`, `calendar_view`, `availability`, `event`, `create_event`,
`update_event`, `delete_event` e `respond_event`. As rotas HTTP correspondentes
continuam no Webmail. Não se reimplementa Graph na CLI Google.

A configuração Microsoft de calendário pode ser uma instância CMAIL separada,
com outro `state.directory` sob `security/cmail/calendar/microsoft`, owner e
consentimento próprios. O host resolve seu Principal pela API, nunca pelo modelo.
Para autorizar somente calendário, usar a fábrica
`cmail.calendar.microsoft.create_api(config)`: ela reutiliza Graph com
`Calendars.ReadWrite`, `User.Read` e identificação, sem permissões Mail.
O fluxo web do host usa `api.service.auth.begin/complete` e a mesma proteção
de estado/nonce do OAuth existente. Não criar outro cliente HTTP ou copiar
cache OMAIL. O fluxo de e-mail anterior mantém seus escopos, sem migração implícita.

IMAP/SMTP, inclusive Microsoft IMAP OAuth, não fornece calendário por si só.
Não há conector CalDAV nesta entrega. `CCalendar` continua apresentação;
a agenda de automações CWH/CA continua dona dos jobs e disparos.
