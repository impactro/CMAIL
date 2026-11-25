# Apresentação CUI

## Linha oficial —17/11/2026

Fábio confirmou `CUI` como branch de desenvolvimento e empacotamento do CMAIL,
assim como dos demais produtos de interface da linha CUI. O checkout local
passou de `main` para `CUI`, acompanhando `origin/CUI` em5d52030. `main`9841af2
é ancestral dessa revisão; seus commits estão incluídos, sem merge adicional.
Os12testes sintéticos de distribuição CUI passaram. Nenhum pacote instalado,
serviço, conta de e-mail ou autenticação foi alterado por essa seleção de fonte.

Na consulta remota, o branch padrão do GitHub ainda era `main`. A atualização
desse padrão permanece pendente: o GitHub CLI deste host não está autenticado.
Isso não impede o checkout local nem a seleção explícita de `CUI` para o corte.

## Integração existente

26.11.7b atualiza o snapshot compartilhado para CUI26.11.7e e revalida a
apresentação. OAuth, provedores, estado e autorização de envio não mudam.

A branch `CUI` transfere os templates Jinja e CSS ao perfil `cmail`. O loader
consulta o snapshot declarado em `cmail/static/vendor/cui`, distribuído no wheel,
com autoescape e contexto Jinja preservados. Não exige um checkout vizinho.

`mailbox-navigation.mjs` conserva consulta, cancelamento, seleção e permissões;
as linhas são renderizadas pelo CUI com texto escapado pelo DOM. A bridge
`cui-navigation.mjs` é gerada e aponta para a release fixada no recibo.

OAuth, owner, CSRF, provedores, anexos, prévia, confirmação e resultados incertos
continuam no CMAIL. O conteúdo de e-mail conserva seu isolamento, incluindo
iframes de leitura/composição existentes. Esta migração não autoriza envios.

Guia canônico: `CUI/docs/uso/consumidores.md`. Compilar o perfil `cmail` e adotar
com `CUI/tools/adopt.py --package cmail --static static --module-bridge cui-navigation.mjs`.
Validar com `--check`, suíte sintética e Browser. Produção permanece separada.
