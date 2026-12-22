# Senhor do Vale

Observatório independente de Jaraguá do Sul: acompanha decisões públicas, conecta documentos e explica os números. Site para celular e computador, com modo claro e escuro e lista de projetos com rolagem infinita.

## Como editar o conteúdo (sem programar)
Todo o conteúdo fica na pasta `conteudo/`. Cada registro é um arquivo de texto.
- **Editar:** em qualquer registro do site, toque em "Editar no GitHub". Ou abra o arquivo aqui no GitHub, clique no lápis, mude o texto e clique em *Commit changes*. Em cerca de 1 minuto o site atualiza.
- **Adicionar:** cada seção do site tem o botão "Adicionar pelo GitHub", que abre um arquivo novo já com o modelo. Ou use *Add file > Create new file* dentro da pasta certa e cole um modelo da pasta `modelos/`.
- **Remover:** abra o arquivo, clique nos três pontos e em *Delete file*.
- **Histórico:** cada registro tem o link "Histórico de alterações", que mostra quem mudou o quê e quando.

## Pastas
| Pasta | O que vai nela |
|---|---|
| `conteudo/projetos/` | Obras, leis, programas e decisões, com linha do tempo e fontes |
| `conteudo/promessas/` | Promessas acompanhadas (Radar) |
| `conteudo/verificacoes/` | Afirmações confrontadas com documentos |
| `conteudo/conexoes/` | Relações documentadas entre entidades |
| `conteudo/explicacoes/` | Textos da seção Entenda |
| `conteudo/pautas/` | Sugestões da população em acompanhamento |
| `conteudo/dinheiro/` | Planilhas `orcamento.csv` e `contratos.csv` |
| `conteudo/sobre.md` | Princípios exibidos em Fontes |
| `config.json` | Nome, e-mail de contato e buscas do Radar |

## Formato de um arquivo
```
---
campo: valor
lista:
- item | outro dado
---
Texto livre (opcional).
```
Datas: `AAAA-MM-DD` (ou `AAAA-MM` onde o modelo permitir). Valores: só números. Links: começam com `https://`. Linhas com `#` são comentários.

## Regras editoriais que o sistema aplica
- Uma verificação com resultado (confirmado, parcialmente confirmado ou contraditório) precisa de pelo menos uma fonte.
- Uma promessa só mostra classificação se tiver critério e evidências.
- Uma conexão exige fontes e contexto.
- Todo projeto exige fonte e data da última verificação.

## Se algo der errado
Na aba **Actions**, um **X vermelho** mostra o arquivo e o erro (por exemplo: "falta o campo nome"). O arquivo com erro fica fora do site até ser corrigido; os outros continuam funcionando.

## Atualização automática (todo dia, sem cadastro manual)
- **Projetos atuais** do ObrasGov.br, a base aberta do Governo Federal: Jaraguá do Sul, Santa Catarina e Brasil (`projetos.json`).
- **Radar e notícias** de cada projeto curado, por feeds RSS públicos (`noticias.json`). A busca de cada projeto é o campo `busca` do arquivo dele.
- O ObrasGov reúne obras com dinheiro federal. Obras pagas só com recursos municipais ou estaduais podem não aparecer na lista automática.
- Depois da primeira coleta, abra `amostra_obrasgov.json`: se `campos_preenchidos` mostrar 0 para valor (`v`), percentual (`p`), município (`m`) ou categoria (`c`), o nome do campo na API é diferente e precisa de ajuste em `coletar.py`.

## Publicar (grátis, uns 5 minutos)
1. Crie um repositório público no GitHub, por exemplo `senhor-do-vale`.
2. Envie todos os arquivos deste zip, incluindo a pasta `.github`. Se o envio ignorar essa pasta, use *Add file > Create new file* e crie `.github/workflows/atualizar.yml`, `.github/workflows/construir.yml` e `.github/ISSUE_TEMPLATE/pauta.yml`, colando o conteúdo dos arquivos do zip.
3. Em *Settings > Pages*, escolha *Deploy from a branch*, branch `main`, pasta `/ (root)`.
4. Na aba *Actions*, habilite os workflows se o GitHub pedir. Rode *Atualizar dados > Run workflow* uma vez: é a primeira coleta e também faz o site descobrir o endereço do repositório, o que ativa os botões de editar e adicionar.
5. O endereço será `https://SEU-USUARIO.github.io/senhor-do-vale/`.

Observações: a branch padrão precisa se chamar `main` (ou `master`). Se o repositório ficar 60 dias sem atividade, o GitHub pode pausar o agendamento; reative na aba Actions. Para testar no computador: `python construir.py` e `python coletar.py` (o segundo precisa de internet).
