# tpchgen-lambda

Generate TPC-H data on S3 in parallel using AWS Lambda.

The `lineitem` table at scale factor 1000, 1,000 Parquet files and 240 GB,
was generated in 12 seconds, by 1,000 Lambda invocations.

The data is generated using [tpchgen-cli](https://github.com/datafusion-contrib/tpcgen-rs) run in parallel using [map-lambda](https://github.com/tomwhite/map-lambda). This ensures the files are byte-identical to the ones `tpchgen-cli parquet --parts N` writes. Nothing is generated or uploaded from your machine.

## Quickstart

This needs [uv](https://docs.astral.sh/uv/), AWS credentials, found as the
`aws` CLI finds them, and an S3 bucket to write to. Deploy the lambdas from
the latest release, in the bucket's region:

```shell
export UV_FIND_LINKS=https://github.com/tomwhite/tpchgen-lambda/releases/expanded_assets/v0.1.0.dev1
uvx --python 3.12 tpchgen-lambda deploy --allow-bucket <bucket>
```

`--allow-bucket` lets the worker write to the bucket. It takes the bucket's
name, not its `s3://` URL. Then generate, here every table at scale factor
100:

```shell
uvx --python 3.12 tpchgen-lambda generate -s 100 -p 100 --row-group-bytes 64MB \
  -o s3://<bucket>/tpch_parquet/scale_factor=100/
```

`--row-group-bytes 64MB` makes row groups of about 64 MB, uncompressed,
rather than tpchgen-cli's 8 MB, so a query engine reading the files makes
fewer requests per file.

The output path follows the naming of
[DataFusion Distributed](https://github.com/datafusion-contrib/datafusion-distributed)'s
benchmarks, which read the suite (`tpch_parquet`) and its parameters from
the path.

The lambdas cost nothing while they aren't running, apart from storing their
logs. `list` shows what's deployed, and `delete` removes it.

## Options

`generate` takes tpchgen-cli's options: `-s/--scale-factor`, `-T/--tables`,
`-p/--parts`, `-c/--compression` and `--row-group-bytes`, plus
`-o/--output`, an `s3://` URL. Each part is one invocation of the `generate`
worker, so `--parts` is both how many files each table has and how many
invocations generate it. Nation and region have rows only in their first
part; their other parts write nothing.

## Limitation: a part must fit in `/tmp`

The worker has tpchgen-cli's library write the part to `/tmp`, then copies
it to S3. A Lambda's `/tmp` is 512 MB, and map-lambda's deploy spec can't
yet ask for more, so each part's file must stay well under that.

`lineitem`, the largest table, is about 230 MB per unit of scale factor
with the default SNAPPY compression (about 160 MB with `ZSTD(1)`), so:

| Scale factor | `--parts`, at least | `--parts`, for ~230 MB files |
|---|---|---|
| 10 | 6 | 10 |
| 100 | 60 | 100 |
| 1000 | 600 | 1000 |

A part that doesn't fit fails its invocation with a write error. Ways round
it, if larger parts are ever wanted: let map-lambda's spec set Lambda's
ephemeral storage (up to 10 GB), or write each part straight to S3 from
`tpchgen-arrow`'s batches, at the cost of no longer sharing tpchgen-cli's
writer.

## Deploying from source

To deploy a checkout's own lambdas, which needs Rust,
[Zig](https://ziglang.org/) and [cargo lambda](https://www.cargo-lambda.info/):

```shell
uv run tpchgen-lambda deploy --from-source --allow-bucket <bucket>
```

## Developing

```shell
cd rust && cargo test        # the worker, writing to file:// URLs
uv run pytest                # the command line
```

`cargo lambda watch`, started in `rust/`, serves the dispatcher and the
worker locally, and `--local` sends `generate`'s calls there, where the
output can be a `file://` URL:

```shell
uv run tpchgen-lambda generate --local -s 0.1 -T lineitem -p 4 -o file:///tmp/tpch/
```

`rust/Cargo.lock` pins `parquet` to the version the `tpchgen-cli` release
was built with: a different one writes a different footer.

## Releasing

Set the version in `pyproject.toml`, run `uv lock`, update the version in
the quickstart's `UV_FIND_LINKS`, and push a tag of the same version
prefixed with `v`, such as `v0.1.0.dev2`. The release workflow checks the
tag matches `pyproject.toml`, builds the dispatcher and `generate` zips with
`python -m map_lambda.deploy build`, and then one pure-Python wheel, with
the zips' checksums in it (in `tpchgen_lambda/deploy.sha256`), so `deploy`
deploys only the zips it was released with. It attaches them all to a
GitHub release, marked as a pre-release for a dev, alpha, beta or release
candidate version. It builds with no caches, and with the Rust toolchain,
Zig and cargo lambda at pinned versions. It attests every zip and wheel it
attaches, so `gh attestation verify <file> --repo tomwhite/tpchgen-lambda`
checks a file came from this workflow. There is no PyPI release: `uvx`
finds the wheel through `UV_FIND_LINKS`.

## AI usage

Code and tests were written with AI assistance from Claude.
