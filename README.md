# CMAIL

Na26.12.9, a renovação Gmail preserva a autorização em falhas temporárias ou
de configuração; `invalid_grant` exige reconexão explícita. Sem retry automático.

Na26.12.8.post1, `cmail.calendar create/edit --meet` gera Google Meet no próprio
evento, reutiliza sala existente e informa geração pendente sem enviar convites.
Veja [calendário](docs/calendar.md).

Na26.12.3, contas e templates usam `python -m cmail.agent`; Google Agenda usa
`python -m cmail.calendar`, com autorização separada. Código do consumidor
FSND/ACAL incorporado ao módulo, sem executores em `tools/` dos agentes.
Ver [CLI de e-mail](docs/agent-cli.md) e [calendário](docs/calendar.md).
Contadores Gmail consultam os detalhes reais dos marcadores; configuração
explícita do host não interpreta o `.env` do agente como standalone.

Linha oficial de desenvolvimento e empacotamento: **`CUI`**. O Webmail usa
o perfil CUI `cmail` distribuído junto do módulo; ver [integração](docs/CUI.md).
`main` preserva a linha anterior e não é a base do próximo corte.

Na26.11.6b, a prévia de envio não vence por relógio: aprovação pertence à
sequência/contexto mantidos pelo host. Claim continua unitário e por snapshot.

[Skills e gestão pelo chatbot](docs/chatbot-email.md): busca, leitura, resumo,
pastas, marcação, movimentação e lixeira; contas e templates do consumidor.

[Microsoft IMAP/SMTP com OAuth](docs/microsoft-imap.md): alternativa explícita
ao Graph, com migração do cache OMAIL e autenticação por dispositivo.
API Python/CLI e contas nomeadas; Gmail pode permanecer fixo no Webmail.

Primeira etapa de [contas nomeadas](docs/named-connectors.md) disponível como
API Python opcional: registro isolado e compatibilidade legada. Consumidores
e OAuth por conector seguem em etapas posteriores.

[Anexos comuns de saída](docs/outgoing-attachments.md) já podem ser preparados
pela API, com bytes e hashes congelados e execução confirmada, sem nova UI.

Evolução em análise: [contas nomeadas e convergência dos conectores](docs/named-connectors-proposal.md).
Escopo completo futuro, com Webmail fixo nesta etapa. O registro Python já
está disponível; migração dos hosts e seletor visual ainda não foram implementados.

Integrações de análise podem usar o [leitor de anotações v1](API.md), vinculado
ao owner já autorizado, com paginação Gmail e leitura de anexos sem alterar a caixa.

[Webmail, lista compartilhada, busca e composição CAW/CWH](docs/webmail-layout.md).

Comece por [operação pelo pacote instalado](docs/installed-package.md).
Testes por provedor e autenticação: [categorias](tests/README.md).
Para validar em outra máquina, use o [protocolo distribuído](docs/validation/README.md)
e seu bundle de leitura sem implementação; conta indisponível fica não executada.
A navegação compartilhada está no módulo; instalação, configuração e OAuth
são aceites próprios de cada consumidor, não consequência de atualizar fontes.

`CMAIL` é o nome técnico do módulo independente que reúne webmail, leitura de
pastas e mensagens, listas de destinatários e disparo controlado de e-mail.
Versão do componente e pacote Python: `26.12.9`.

Envio de novas mensagens aceita `cc` e `bcc` na API, CLI e Webmail, com
prévia e confirmação dos três grupos. Veja [Cc e Bcc](docs/cc-bcc.md).

Download de anexos recebidos: Gmail resolve a parte MIME estável antes de
obter o identificador atual do provedor; IMAP oferece download na INBOX por
`BODY.PEEK[]`, sem marcar leitura. Limite de25MiB por arquivo. Validação real
e limitações: [recibo do devServer](docs/validation/devserver-20261105.md).

Configuração inicial Gmail hospedada: o administrador pode importar o JSON
de um cliente Google Web quando o host habilita explicitamente o contrato
de [onboarding hospedado](docs/configuration-host.md#onboarding-gmail-hospedado).
Salvar exige aplicação pelo host; o consentimento Google acontece depois,
pelo fluxo OAuth nativo, e não é concedido ao importar o arquivo.

Conteúdo Google genérico: Drive paginado, Docs, valores/formatação e metadados
de gráficos Sheets e Slides pela
API Python autenticada. Escritas exigem prévia persistente, confirmação e
claim único, inclusive quando a resposta é incerta. Gmail não concede Drive;
consentimento é sempre explícito e pode existir sem caixa de email. Veja o
[contrato Google e integração do adaptador](docs/google-content.md).
`python -s -m cmail google-content-contract` publica somente o contrato, sem
carregar credenciais. Conta Google e email reais **não homologados aqui**.

A apresentação herda o provedor CA/CWH de mesma origem mais próximo, com
tokens `--ca-ui-*` no html. Fonte, dimensões e cores explícitas do host são
preservadas; standalone conserva a base local. Veja
[herança de tema](docs/theme-integration.md).

Configuração administrativa para hosts: `CmailConfiguration` oferece leitura,
validação, edição por revisão e comparação com o Config ativo. Novas instâncias
usam o par `config/cmail.config.json` / `config/cmail.config.md`, sem busca por
fontes concorrentes. Contrato e aplicação em
[configuração pelo host](docs/configuration-host.md).

Estado persistente da conexão: **`security/cmail/` na raiz da instância**.
Banco, tokens e segredos ficam fora do Git e da limpeza de temporários.
Veja o [padrão de armazenamento e migração](docs/state-storage.md).

A manutenção separa autenticação, provedores, rotas e persistência; limita
memória de prévias e executa operações síncronas fora do loop ASGI. O relatório
de tamanho, recursos, compatibilidade e preparação para o CWH está em
[manutenção do CMAIL](docs/maintenance.md).

Template e assinatura são independentes. O webmail oferece modal, importação
de HTML/logos e prévia sem envio. Novas mensagens, respostas e encaminhamentos
têm preferências próprias, herdadas da empresa até uma escolha pessoal.
Veja [aparência do e-mail](docs/mail-appearance.md) para arquivos no workspace
e integração genérica com outros sistemas.

Gmail por arquivo também oferece envio SMTP/XOAUTH2 explícito no schema `1.3`,
com `gmailFile.transport="smtp"`. TLS e confirmação da caixa pelo SMTP Google
são obrigatórios; não depende da Gmail API e não existe fallback automático.
Os schemas anteriores continuam usando API. Detalhes em
[Gmail por arquivo](docs/gmail-file.md).

Gmail por arquivo `authorized_user`, sem SSO e com consentimento explícito
opcional, está documentado em [Gmail por arquivo](docs/gmail-file.md).
[Templates e fachada de envio](docs/email-templates.md) preservam prévia e
confirmação em duas fases. Instalação e autenticação precisam ser verificadas
no host consumidor; a atualização do fonte não as comprova.

Na composição ASGI, uma caixa ainda não vinculada apresenta uma ação simples,
mas nunca tenta carregar Microsoft ou Google dentro do `iframe`. O link promove
o OAuth para a janela principal e o host pode devolver o navegador diretamente
ao Webmail por `oauthSuccessPath`. O componente registra no host um
prefixo exclusivo de `state`, recebe o retorno na própria rota interna e
continua responsável por nonce, PKCE, tenant, conta e proprietário.
Redirects internos são derivados do `root_path` ASGI, portanto conservam o
prefixo montado sem depender do nome de rota escolhido pelo host.

O módulo agora é dono da ferramenta Webmail e pode existir de duas formas com
o mesmo código: aplicação FastAPI standalone ou subaplicação ASGI incorporada por outro
runtime. Ele não importa `ca.*`, não reutiliza banco, sessão ou token do
CraniaAgent e oferece uma API Python pública baseada em identidade e
capacidades.

A API incorporável também é dona do histórico de ações por `ownerId` e da
consulta de disponibilidade Microsoft. Assim, tools de agentes consultam e
operam a caixa pelo contrato CMAIL; o host conserva apenas o escopo SSO e as
confirmações explícitas, sem voltar a implementar Graph, Gmail ou IMAP.
O estado público de conexão e a preferência `webmailEnabled` também pertencem
ao módulo e são isolados por `ownerId`: desligar a interface Webmail não revoga
a autorização usada pelas rotinas permitidas do agente.

## Execução

Requer Python 3.10 ou superior.

Cada autoexecução standalone representa exatamente uma conta. Para manter duas
contas, crie duas pastas operacionais com `.env`/`.bat`, JSON, estado e portas
diferentes; o pacote Python instalado continua único. O modo standalone não usa
`workspaceId` para multiplicar caixas dentro do mesmo processo.

O modo inicial `setup` abre um assistente local para escolher Outlook, Gmail ou
IMAP/SMTP. Depois de salvar, o processo standalone se reinicia. Outlook e Gmail
iniciam OAuth obrigatório sem pedir o e-mail antecipadamente: a primeira
identidade verificada pelo provedor fica vinculada à instância, e outra conta é
recusada até uma reconfiguração explícita. IMAP usa os dados informados na
configuração e abre o webmail local.
Segredos são gravados em arquivos com ACL restrita; o JSON mantém somente as
referências. Ao reconfigurar, os campos não sensíveis retornam preenchidos e um
segredo vazio preserva a referência já configurada. O antigo modo `demo`
permanece apenas para testes controlados.

O `.env` possui somente `CMAIL_CONFIG_FILE=<caminho>`. O JSON indicado segue
schema fechado `1.1`; chaves ausentes ou desconhecidas são recusadas e caminhos
relativos partem da pasta desse JSON. Configure nele `microsoft.clientId`,
`microsoft.tenantId`, `microsoft.clientSecretFile` e
`microsoft.redirectUri`. Em execução local, o redirect deve usar `localhost` e
terminar em `/auth/callback`. Em composição, ele pode apontar para o callback
raiz já autorizado do host, que encaminha somente estados registrados pelo
CMAIL. A aplicação registrada recebe `openid`, `profile` e `email` para
identidade, além de `User.Read`, `User.ReadBasic.All`, `Mail.ReadWrite`,
`Mail.Send`, `Contacts.Read` e `Calendars.ReadWrite` para as capacidades
publicadas pelo módulo.
O MSAL inclui `openid/profile` no protocolo. Por padrão, o CMAIL exclui
`offline_access`, portanto a expiração do token pode exigir novo login.
Em schemas `1.1` ou posteriores, `microsoft.offlineAccess: true` habilita
explicitamente a renovação persistente pelo MSAL. A ausência ou `false` conserva
o comportamento anterior; texto `"true"` não é aceito. Essa escolha prolonga o
acesso e exige autorização administrativa específica e uma nova conexão Microsoft.
Tokens renováveis permanecem no mesmo cache DPAPI, sob a conta Windows do serviço;
não são copiados ao CA, ao prompt, ao Git ou a outro proprietário. A política do
Entra pode revogar ou exigir interação mesmo com renovação habilitada.
O rollback para versão anterior exige remover a chave opcional antes de instalar
o wheel anterior. Desligar a opção não revoga tokens já concedidos: para revogar
o acesso, usar a desconexão normal do CMAIL e autorizar novamente se necessário.
`server.sessionHours` controla somente a sessão web local do CMAIL e aceita de
1 a 720 horas (30 dias); a validade do token OAuth do Microsoft Graph continua
sendo definida pelo Microsoft Entra/MSAL.

Falhas transitórias na renovação conservam a autorização e não disparam envio
ou login automático. O conector usa `acquire_token_silent_with_error` para
preservar o código OAuth retornado pelo MSAL; uma falta de token, concessão
inválida ou HTTP401 do Graph pede reconexão. Não há repetição automática de
envios com recibo incerto.

O schema `1.0` anterior continua legível para rollback. O modo `imap` agora
também abre a interface web, sempre como instância local de uma única conta.
Gmail usa OAuth próprio e a API Gmail com `openid`, `email`, `gmail.modify` e
`gmail.send`; Outlook mantém Microsoft Graph com as permissões já documentadas.

```powershell
python -m cmail check-config
python -m cmail status
python -m cmail list-folders
python -m cmail list-messages --folder INBOX --limit 50
python -m cmail serve
```

Dependências web declaradas: FastAPI, Starlette/Jinja e Uvicorn. Para validar o checkout e
construir o wheel sem instalar no host:

```powershell
python -m pytest -q
python -m pip wheel . --no-deps --wheel-dir dist
```

`serve` usa Uvicorn e abre `http://127.0.0.1:7420/`. A versão aceita
IMAP/SMTP com SSL ou STARTTLS. Corpos HTML são convertidos em texto antes de
chegar à interface; imagens remotas não são carregadas. Anexos são apenas
inventariados nos provedores que não oferecem obtenção segura; no Microsoft
Graph, a API também permite obter o conteúdo do anexo autorizado.

No Outlook, Gmail e IMAP, a ferramenta lista pastas e mensagens, lê o corpo como
texto, marca lida/não lida, move, responde, encaminha e envia. No IMAP,
movimentação exige `MOVE` ou `UIDPLUS`; nunca há expurgo geral da caixa.
O encaminhamento IMAP/Gmail preserva somente texto, sem anexos, e a confirmação
da interface explicita esse limite. O provider
Microsoft Graph também implementa download de anexos, contatos, diretório,
calendários, disponibilidade e gestão confirmada de eventos. Gmail e IMAP
falham explicitamente nas capacidades que seus providers ainda não oferecem.
Proxy de imagens, campanhas e editor HTML rico continuam fora desta fatia.

A interface usa uma barra contextual de ícones no cabeçalho para a mensagem
selecionada, com rótulos acessíveis, dicas e navegação anterior/próxima. Ações
dependem das capacidades do principal e do provider. O mesmo ícone **Excluir**,
na mesma cor, move para a lixeira fora dela e exclui definitivamente dentro
dela, por operações de API separadas. Mover para a lixeira é imediato, sem
confirmação; somente excluir definitivamente abre a confirmação. A lixeira
habilita a ação recuperável independentemente do flag genérico de movimentação;
a exclusão definitiva exige suporte/autorização do provedor e verifica a pasta
real da mensagem. Pastas têm ícones e nomes de apresentação, preservando seus IDs.
Busca consulta o provedor e aproximações nas até 40 prévias recentes, conforme
[escopo da busca](docs/webmail-layout.md); não é limitada à lista visível nem
índice fuzzy integral da caixa. As classes `cm-*` e os
tokens `--ca-ui-*` mantêm o tema do host quando incorporado e a base neutra
quando independente, sem depender de assets privados do CA.

No Microsoft Graph, a listagem usa somente propriedades do recurso
`mailFolder`; o ID da caixa de entrada é resolvido pela rota conhecida
`/me/mailFolders/inbox`. Isso evita depender de `wellKnownName` dentro do
`$select`, que o contrato dessa coleção não expõe.

## Listas e disparo

Uma lista é importada por JSON:

```json
{"name":"Clientes ativos","recipients":[{"name":"Exemplo","address":"pessoa@example.com"}]}
```

```powershell
python -m cmail lists --input-json lista.json
python -m cmail send-prepare --input-json mensagem.json
python -m cmail send-execute --draft-id ID --confirmation-token TOKEN --execute
```

O JSON de mensagem aceita `recipients` ou `listId`, além de `subject` e `body`.
`bodyHtml` opcional preserva o template rico no mesmo rascunho confirmado:
Gmail/SMTP recebem multipart/alternative e Graph recebe conteúdo HTML.
O consumidor fornece texto alternativo em `body`, renderiza e mostra a prévia
antes da execução. `CmailApi.describe().sendFormats` permite verificar a
capacidade no pacote instalado. Anexos de envio ainda são recusados.
A distribuição `26.10.28` inclui imagens PNG/JPEG por CID, opcionais e
vinculadas ao mesmo snapshot confirmado; detalhes e limites em
[imagens internas](docs/inline-images.md). Verificar a instalação no consumidor.
A preparação não envia nada: cria journal e token único com validade de dez
minutos. A execução consome o token antes do SMTP. Se houver falha depois disso,
o estado fica incerto e não existe retry automático.

Quando há vários destinatários, o SMTP usa envelope Bcc e não publica a lista
no cabeçalho recebido por cada pessoa.

## Component Manager

O wheel publica `cmail = cmail.cm:describe` em
`crania_agent.components`, contrato CM 2. As skills vivem em `cmail/skills/` e
são descobertas pelo CraniaAgent sem cópia. Instalação e habilitação continuam
separadas; um agente seleciona somente as operações realmente permitidas.

O descritor CM 2 mantém somente operações CLI com IDs aceitos pelo Component
Manager. A factory pública `cmail:create_api` e seu contrato estruturado ficam
separados em `CmailApi.describe()` e no entry point
`crania_agent.component_apis`. Um host cria um `Principal` somente depois
de validar sua própria assertion e concede
capacidades explícitas (`mail.read`, `mail.manage`, `mail.send` e
`lists.manage`). Cookies e tokens web nunca são usados como autorização da API
Python. Veja [API.md](API.md).

A aplicação ASGI é publicada em `crania_agent.component_apps` como
`cmail.web:create_component_app`. A fábrica segue o contrato comum
`(agent_root, host_services)`; a autenticação da conta permanece própria. Somente
em composição o principal confiável do host permite uma caixa por `workspaceId`;
isso não altera a cardinalidade unitária da autoexecução local. Em composição,
`configFile` aponta diretamente para o JSON e evita que o módulo interprete o
`.env` completo do agente. Um host FastAPI incorpora a mesma interface standalone
com `app.mount("/cm/cmail", create_app(config))`, preservando assets, OAuth,
CSRF e rotas sob o prefixo montado. Se o redirect Microsoft termina na raiz
`/auth/callback`, o host deve oferecer `registerOAuthCallback`; o CMAIL registra
`cmail.` e a rota interna `/cm/cmail/auth/callback` durante a composição.
O serviço opcional `oauthSuccessPath` deve ser um caminho da mesma origem; URLs
absolutas e caminhos `//` são recusados.

Estado e dados pessoais ficam em `state.directory/cmail.sqlite3`. Tokens MSAL
e Google ficam em binários DPAPI sob `state.directory/security`. O JSON contém
somente referências para segredo/senha; esses valores nunca ficam no JSON.
Nenhum banco,
usuário, prompt ou regra departamental da LIA foi copiado para o componente.
Veja [ARCHITECTURE.md](ARCHITECTURE.md).
Além de mensagens, a API Python e a aplicação montável expõem anexos, contatos,
diretório e calendário. Alterações externas continuam exigindo confirmação.
Os métodos `connection_status`, `set_webmail_enabled`, `disconnect_owner`,
`system_send` e `invalidate_owner` existem exclusivamente para o host
implementar recuperação de acesso e revogação de credenciais sem manter um
segundo armazenamento de tokens no runtime consumidor.

## Atualização do checkout e consumidores

`git pull` atualiza somente o fonte. A instância standalone reflete a mudança
depois de instalar o wheel e reiniciar `python -m cmail serve`; o CA reflete a
mudança depois de instalar o mesmo wheel no runtime compartilhado e reiniciar o
serviço hospedeiro afetado. A porta standalone não participa da aplicação ASGI incorporada.

Cada origem OAuth precisa de um redirect registrado e coerente com a URL que o
navegador realmente alcança. Uma instância local usa `localhost`; a composição
no CA usa o DNS público/interno e o callback raiz autorizado do CA. O `state`
identifica o fluxo e o host o encaminha à rota montada do CMAIL. Quando ambos são
homologados na mesma máquina, use JSONs de instância distintos, ainda que
referenciem o mesmo cadastro de aplicativo e a mesma área de estado autorizada.
Pull ou reinstalação nunca substitui esses JSONs nem autorizações.

## Extração de valores em e-mails recentes

`cmail.extraction.find_recent_value` recebe um provider CMAIL, `subject_contains`,
`pattern` (REGEX), `last_minutes`, `group` opcional e `sender` opcional. Retorna
`Extraction(message_id, received_at, value)` ou `None`. O título é comparado sem
acentos e sem distinção de maiúsculas. Datas exigem fuso; a janela dos últimos
X minutos pode ser intersectada com `after`, como o início de um RPA.
Somente a mensagem mais recente correspondente é aberta; valores repetidos são
deduplicados. Valores distintos geram `AmbiguousExtraction`, sem reaproveitar
código antigo. O módulo não registra tokens nem marca mensagens lidas.

`wait_for_recent_value` acrescenta `poll_seconds` (30), `timeout_seconds` (300)
e `wait`, callback de espera cancelável fornecido pelo consumidor. As credenciais
continuam no provider configurado; a biblioteca não procura cofres ou clientes.

### Apresentação compatível com CA —26.10.14a

A raiz `cm-page` delimita o tema. Classes públicas: cm-shell, cm-header, cm-sidebar, cm-mailbox, cm-message-list, cm-reader, cm-compose, cm-settings.
A folha `cm-theme.css` e a ponte `cm-theme.js` usam os tokens
`--ca-ui-*` do ancestral CA acessível na mesma origem. Trocas de tema são
refletidas sem reconstruir o formulário. Fora do CA, o módulo usa base neutra.
IDs e classes funcionais antigos permanecem; não sobrescrever seletores
globais. Extensões compartilhadas podem usar app-*; CSS exclusivo deve ter
prefixo próprio. Não relaxar CSP, sandbox ou autenticação para herdar cores.
