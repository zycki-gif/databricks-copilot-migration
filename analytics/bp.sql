CREATE OR REFRESH MATERIALIZED VIEW bronze_bp
COMMENT 'Histórico de ensaios sintéticos publicados. Uma linha por execução, documento, papel e empresa.'
AS SELECT * FROM read_files(
  '${lakeshift.input}', format => 'json',
  schema => 'execucao STRING, publicado_em TIMESTAMP, versao STRING, documento STRING, papel STRING, empresa STRING, acao STRING, acao_inicial STRING, motivo STRING, pedidos_brl BIGINT'
);

CREATE OR REFRESH MATERIALIZED VIEW silver_bp (
  CONSTRAINT lote_completo EXPECT (linhas = 340 AND repeticoes = 1) ON VIOLATION FAIL UPDATE,
  CONSTRAINT valor_valido EXPECT (pedidos_brl IS NOT NULL AND pedidos_brl >= 0) ON VIOLATION FAIL UPDATE,
  CONSTRAINT chave_valida EXPECT (documento IS NOT NULL AND papel IN ('Cliente','Fornecedor') AND empresa IN ('Sul','Leste') AND versao IS NOT NULL AND publicado_em IS NOT NULL) ON VIOLATION FAIL UPDATE,
  CONSTRAINT destino_valido EXPECT (acao IN ('Criar','Ampliar','Manter','Reter') AND acao_inicial IN ('Criar','Ampliar','Manter','Reter')) ON VIOLATION FAIL UPDATE
)
AS SELECT *,
  count(*) OVER (PARTITION BY execucao) AS linhas,
  count(*) OVER (PARTITION BY execucao, documento, papel, empresa) AS repeticoes
FROM bronze_bp;

CREATE OR REFRESH MATERIALIZED VIEW gold_bp
COMMENT 'Último ensaio sintético de BP. Cada linha é uma visão documento × papel × empresa. Valores inteiros em reais. Não representa faturamento.'
AS SELECT execucao, publicado_em, versao, documento, empresa, papel, acao, acao_inicial, motivo, pedidos_brl,
  IF(acao = 'Reter', 1, 0) AS visao_retida,
  IF(acao = 'Reter', pedidos_brl, 0) AS retido_brl,
  IF(acao_inicial = 'Reter', pedidos_brl, 0) AS retido_inicial_brl,
  IF(acao_inicial = 'Reter' AND acao <> 'Reter', pedidos_brl, 0) AS liberado_brl
FROM silver_bp
QUALIFY dense_rank() OVER (ORDER BY publicado_em DESC, execucao DESC) = 1;
