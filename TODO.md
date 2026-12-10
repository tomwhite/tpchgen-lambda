# TODO

- Report what a `generate` call cost. Pass `invocation_stats` and
  `dispatcher_stats` lists to `map_lambda.map_unordered`, then price them
  with `map_lambda.cost` (`fetch_reports`, then `estimate_cost`), which
  joins them with Lambda's CloudWatch REPORT lines. That needs the
  `diagnostics` extra and `logs:StartQuery` on the functions' log groups,
  and waits some seconds for CloudWatch, so perhaps behind a `--cost` flag.
