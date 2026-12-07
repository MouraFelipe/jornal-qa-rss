# Jornal QA – feeds combinados

Junta vários feeds em 3 links RSS (um para cada slot grátis do MonitoRSS). Atualiza sozinho a cada 30 minutos.

| Arquivo gerado | Fontes |
|---|---|
| `qa.xml` | DEV.to #testing, Google Testing Blog, Evil Tester, Automation Panda |
| `comunidade.xml` | r/QualityAssurance, TestGuild |
| `dev-ti.xml` | Hacker News, TabNews, Martin Fowler (só posts com palavras-chave) |

## Para adicionar ou remover fontes
Edite o `feeds.json` direto no GitHub e salve. Na próxima execução já vale.

## Arquivos
- `feeds.json` – lista de feeds e palavras-chave
- `merge_feeds.py` – script que junta os feeds
- `.github/workflows/atualizar-feeds.yml` – agendamento no GitHub Actions
