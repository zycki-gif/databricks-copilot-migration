# LakeShift AI

Migração de cadastros sintéticos entre ERPs fictícios. O analista importa um CSV, mapeia Clientes v1 e simula até 100 registros. Um revisor independente decide se a versão pode ser executada. O Lakeflow Job valida o lote em PySpark e gera dois CSVs. A integração direta com ERPs está fora do escopo.

## Apresentação de cinco minutos

**Pergunta de abertura** — Quanto do valor em pedidos retidos depende de uma única decisão cadastral?

1. **Databricks Apps** · Abra Parceiros · BP. Compare os nomes do DOC-0180 e escolha AR-0180 com uma justificativa. A exposição cai de R$ 2.702.349 para R$ 2.548.916. Mostre a diferença entre um parceiro e suas visões.
2. **Lakeflow Jobs** · Em Reconciliar e exportar, valide a versão e clique em Atualizar validação. A publicação é opcional e compartilhada. O botão Publicar esta versão no SDP dispara outro job, que reconstrói o lote sintético e confere em Spark os valores por visão antes de gravar o arquivo no volume. Consulte o estado até a conclusão. Para uma apresentação rápida use a versão de exemplo já publicada.
3. **Spark Declarative Pipelines** · Abra Pipeline SDP na barra lateral. Mostre o fluxo e as regras de qualidade em [bp.sql](analytics/bp.sql). A Bronze lê o histórico de arquivos JSON. A Silver exige 340 visões por execução, chaves únicas, valores válidos e ações conhecidas. A Gold seleciona a publicação mais recente e calcula os indicadores por visão. As três camadas são views materializadas no Unity Catalog.
4. **AI/BI Dashboard** · Abra Painel executivo e atualize os dados. Mostre as 71 visões retidas, R$ 153.433 liberados e as maiores pendências. Consulte as tabelas de causas e prioridades para escolher a próxima ação de saneamento.
5. **Genie** · Abra Perguntar ao Genie. Pergunte “Quanto foi liberado por empresa?”. Para essa decisão, espere R$ 80.213 na Leste e R$ 73.220 na Sul. Pergunte “Quantas visões estão retidas?” e “Qual o valor total dos pedidos retidos em reais?”. A fonte configurada é apenas gold_bp. As permissões no catálogo continuam sendo a fronteira de acesso.

O painel e o Genie consultam o último ensaio publicado, não as mudanças locais da sessão. A publicação grava o resultado sintético, sem e-mails de usuários, justificativas ou uploads de projetos. Os valores indicam pedidos desbloqueados e não faturamento. Não some valores de execuções distintas. Os números acima correspondem à escolha única AR-0180.

## Parceiros · BP

O Grupo Sul adquire a Distribuidora Leste. Na virada de ERP, a equipe precisa evitar cadastros duplicados, preservar os papéis de compra e venda e explicar quais pedidos continuam retidos. Os nomes, documentos de teste, políticas, empresas e valores são fictícios. Todo o cenário é gerado em `src/partners.py`.

Na barra lateral selecione **Parceiros · BP**. O ensaio funciona com uma conta e mantém as decisões apenas durante a sessão.

1. Em **Resolver conflitos**, compare as fontes do documento DOC-0180. Ele já existe no destino e tem três visões. Escolha o cadastro regional AR-0180 e uma justificativa simulada. O valor dos pedidos retidos cai de R$ 2.702.349 para R$ 2.548.916. A diferença indica pedidos desbloqueados no ensaio, sem representar receita realizada.
2. Em **Investigar parceiro**, escolha **Liberação parcial** e consulte DOC-0028. A ausência de confirmação bancária impede a visão de fornecedor. A visão de cliente segue para criação. Confira os contatos e pontos de entrega. Em **Todas**, consulte DOC-0026 para observar um endereço recuperado de uma fonte secundária.
3. Em **Reconciliar e exportar**, valide a versão no Databricks, atualize o estado e baixe o ZIP. O app gera os arquivos somente quando os indicadores e a assinatura do plano coincidem com o retorno do job. A exportação separa criação, visões, dependentes, pendências, vínculos e diagnóstico. O arquivo de decisões aparece quando houver escolhas manuais. As referências NOVO são provisórias. O pacote serve para ensaio e não é um layout de importação de ERP.
4. Desfaça uma decisão e compare os indicadores. Cada conjunto de escolhas tem uma assinatura própria. Uma versão já verificada pode ser reutilizada enquanto a sessão estiver ativa.

### Como interpretar a reconciliação

- 420 linhas de origem representam 240 documentos sintéticos, dos quais 48 já existem no destino. Para escolher o registro principal, a simulação prioriza validação e data de revisão. Nomes divergentes com a mesma prioridade exigem decisão humana. A origem de cada campo consolidado é rastreável.
- As 340 visões são combinações distintas de documento, papel e empresa. Inicialmente há 161 criações, 66 ampliações, 39 visões existentes mantidas e 74 retenções. Uma ampliação pode usar um BP existente ou um BP criado no próprio lote. Os registros secundários contribuem com seus vínculos e pedidos mesmo quando não fornecem o nome.
- Endereço ausente retém ambas as funções. E-mail é obrigatório para clientes e confirmação bancária para fornecedores. Cada um dos 601 contatos e locais de entrega é associado à visão da origem ou recebe motivo de retenção. Há um contato sem pai proposital.
- A consolidação é Python em memória. O job aceita apenas escolhas entre candidatos sintéticos e reconstrói a mesma versão. O Spark compara as somas por visão nas duas direções. Os pedidos são valores inteiros em reais, distintos por cadastro. A assinatura detecta diferenças entre os planos e não constitui aprovação humana.
- O modo BP é independente dos projetos Clientes v1. Não importa dados reais, não altera projetos, não chama modelos e não grava dados no ERP. As execuções serverless podem consumir cota.

## Demonstração com uma conta

Escolha **Demonstração individual** na barra lateral. Importe o exemplo integrado e aceite o mapeamento para simular as primeiras 100 linhas. Clique em **Simular revisão e executar teste** e depois em **Atualizar estado**. Compare os dois lotes, consulte o assistente e baixe os CSVs. O job recebe apenas o parâmetro fixo `smoke`. Os CSVs sintéticos aparecem na saída da tarefa e ficam disponíveis no app durante a sessão. Nenhum projeto real é alterado. A execução e as perguntas podem consumir cota.

## Demonstração com duas contas

1. Na área **Projetos** do Databricks Apps, conceda CAN_USE no app aos participantes. Restrinja o volume, a edição do job e a pasta do bundle às identidades técnicas e aos administradores. Os participantes usam apenas o app.
2. Crie um projeto com o e-mail de outro revisor. Opcionalmente indique um observador. Os perfis são vinculados ao projeto na criação. Use contas de teste.
3. Baixe o exemplo sintético, importe o CSV, confira as sugestões e salve o mapeamento. As transformações são fixas por destino. Simule e envie para revisão. A duplicidade na simulação considera apenas a amostra.
4. Entre com a conta revisora, confira a versão e aprove ou devolva com justificativa. Como analista, execute e atualize o estado. Investigue rejeições, pergunte “Quantas linhas têm UF inválida?” e prepare os dois arquivos. Importe os identificadores como texto ao abrir em planilhas.
5. Com a primeira execução selecionada, importe o exemplo corrigido. Se as colunas forem compatíveis o app mantém o mapeamento. Repita simulação, revisão e execução. Consulte a versão anterior pelo seletor.

| Lote | Válidos | Rejeitados | Ocorrências | UF inválida |
| --- | ---: | ---: | ---: | ---: |
| Original | 920 | 80 | 85 | 15 |
| Corrigido | 950 | 50 | 55 | 15 |

O gerador em `src/engine.py` preserva 00042 e cria dez pares duplicados. Cinco linhas acumulam dois erros. Não envie dados pessoais, arquivos de terceiros ou fórmulas de planilhas.

## Desenvolvimento

Python 3.11, Java 21 e CLI Databricks 1.22.1. O perfil deve apontar para um workspace com Unity Catalog, Apps, compute serverless e endpoint compatível com chat. Ajuste as variáveis do bundle para seu catálogo, schema e modelo. O bundle gerencia o volume, dois jobs, um pipeline serverless, o painel, o Genie e o app com identidade própria. O manifesto do app fica em `resources/portal.app.yml`. O warehouse padrão é Serverless Starter Warehouse. Para outro, defina BUNDLE_VAR_warehouse_id. A identidade de implantação precisa de acesso ao warehouse, criação de schema e views materializadas, pipelines, dashboards e Genie. Para outros usuários, conceda acesso explícito ao painel, espaço do Genie, warehouse, catálogo, schema e SELECT na Gold. O painel usa credenciais do visualizador. O acesso ao app permite acionar os jobs de demonstração. Restrinja-o aos participantes autorizados.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check src tests
ruff format --check src tests
mypy src/engine.py src/service.py src/copilot.py src/demo.py src/partners.py src/partner_ui.py src/snapshot.py src/app.py
SPARK_LOCAL_IP=127.0.0.1 PYSPARK_PYTHON="$PWD/.venv/bin/python" python -m pytest -q --cov=engine --cov=partners --cov-fail-under=80

databricks auth login --host "$DATABRICKS_HOST" --profile lakeshift
databricks bundle validate --strict -t dev -p lakeshift
# Somente em um destino vazio, materialize a Gold antes de criar o Genie.
databricks bundle deploy -t dev -p lakeshift --select volumes.data,pipelines.bp,jobs.publish_bp
databricks bundle run -t dev -p lakeshift publish_bp
# Deploy regular
databricks bundle deploy -t dev -p lakeshift
databricks bundle run -t dev -p lakeshift migrate
databricks bundle run -t dev -p lakeshift portal
databricks bundle summary -t dev -p lakeshift
```

O job publish_bp gera por padrão o exemplo DOC-0180. O Genie exige a Gold ao criar o espaço. O CD executa publish_bp antes do deploy completo apenas se a tabela não existir. Nas demais execuções, use o app para publicar novas decisões. Não há agendamento. A publicação usa compute de jobs, SDP, armazenamento e o warehouse nas consultas. Confira as permissões de visualização antes da apresentação. O CD não substitui automaticamente a última rodada por dados de exemplo.

A execução padrão do job migrate usa o modo smoke com dois lotes sintéticos em memória. Retorna os CSVs sintéticos na saída do notebook sem escrever no volume. O caminho com aprovação usa a chave de projeto, versão e tentativa gerada pelo app. O job confere o hash da configuração, os perfis e a entrada. O app só libera arquivos com manifesto, hashes válidos e sucesso do job. Tentativas após falha usam outra pasta. Pare o app quando ocioso com `databricks apps stop NOME -p lakeshift`. A destruição do bundle pode excluir dados do volume gerenciado.

## Entrega contínua

O workflow LakeShift verifica PRs e pushes na main em runner Linux sem acesso ao workspace. O teste de integração usa Spark real local e substitutos para Files e Jobs. Para publicar, configure o ambiente GitHub `prod` restrito à branch `main`, as variáveis DATABRICKS_HOST e DATABRICKS_CLIENT_ID e uma identidade de serviço exclusiva. Não grave tokens no Git.

O deploy manual usa OAuth M2M. Configure DATABRICKS_CLIENT_SECRET como segredo do ambiente `prod`, disponível apenas na etapa de publicação. Antes do vencimento, gere outra credencial da mesma identidade, atualize o segredo, teste pela main e revogue a credencial antiga. Não use um token pessoal. O destino prod separa volume e tabelas em `lakeshift_bp_prod`. O responsável pelo workspace deve criar esse schema e conceder ao principal USE CATALOG, USE SCHEMA, CREATE TABLE, CREATE MATERIALIZED VIEW, CREATE VOLUME e acesso ao warehouse. Após criar o app, o workflow concede READ_VOLUME e WRITE_VOLUME ao principal do aplicativo no volume que o deploy gerencia. Na primeira implantação, o responsável pelo schema concede ao principal do app USE SCHEMA e verifica USE CATALOG e acesso ao modelo. Não é necessário dar MANAGE no catálogo ao deploy. Os usuários finais precisam das permissões de visualização separadamente.

Para migrar futuramente para [federação OIDC](https://docs.databricks.com/aws/en/dev-tools/auth/provider-github), troque o tipo de autenticação para `github-oidc`, remova o segredo e sua verificação, habilite `id-token: write` apenas no job de publicação e confira o sujeito com `gh api 'repos/{owner}/{repo}/actions/oidc/customization/sub'`. Se `use_immutable_subject` for verdadeiro, use o valor de `sub_claim_prefix` seguido de `:environment:prod`. Somente no formato legado padrão o sujeito é `repo:OWNER/REPO:environment:prod`. A política de federação exige acesso ao console ou às APIs de conta, indisponíveis na [Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).

Em Actions, execute LakeShift manualmente na main. Após os testes, a CLI valida o destino prod, publica o bundle, executa o teste distribuído e só então inicia a revisão do app. Se o teste falhar, verifique o job atualizado antes de reexecutar. Para retornar ao código anterior reverta o PR e publique novamente. Preserve compatibilidade dos arquivos históricos. [Modos de deployment](https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes) e [GitHub Actions](https://docs.databricks.com/aws/en/dev-tools/ci-cd/github).

## Evidências e limites

- Motor e fluxo local com PySpark testados nos dois lotes, inclusive bloqueio antes da aprovação, acesso cruzado, repetição da chave e preservação dos arquivos. O teste remoto de desenvolvimento passou nos dois lotes em 19/12/2026. A verificação com duas contas reais continua pendente.
- Streamlit hospeda a interface e as operações de servidor. O volume armazena CSVs e JSON sem sobrescrita pelo app. A proteção depende de permissões UC. Não há armazenamento WORM, banco transacional, API REST independente ou tabelas Delta. A entrada e a saída passam pela memória do driver. O limite de 50 MB é de entrada e não garante capacidade para qualquer formato.
- O modelo recebe apenas cabeçalhos autorizados ou uma métrica. O assistente suporta contagens por um único motivo e confere a resposta com o agregado. Erros acionam o cálculo local. A auditoria registra a preparação do download e uso de tokens quando retornado pelo endpoint.
- Ainda faltam medições de concorrência, três execuções de 100 mil linhas, avaliação rotulada em MLflow, alertas, testes de acessibilidade, recuperação com falha real e custos. App ativo, compute serverless, armazenamento e inferência podem consumir cota. Nenhum valor financeiro foi medido.
