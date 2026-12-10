"""The `tpchgen-lambda` command line."""

import asyncio
import re
import time
from typing import Any

import click
import map_lambda
import map_lambda.deploy

from tpchgen_lambda.deploy import PROJECT, SPEC

TABLES = ["nation", "region", "part", "supplier", "partsupp", "customer", "orders", "lineitem"]

_UNITS = {
    "": 1,
    "b": 1,
    "kb": 1000,
    "k": 1 << 10,
    "kib": 1 << 10,
    "mb": 1000**2,
    "m": 1 << 20,
    "mib": 1 << 20,
    "gb": 1000**3,
    "g": 1 << 30,
    "gib": 1 << 30,
}

_COMPRESSION = re.compile(
    r"UNCOMPRESSED|SNAPPY|LZ4|LZ4_RAW|ZSTD\(\d+\)|GZIP\(\d+\)|BROTLI\(\d+\)", re.IGNORECASE
)


def parse_tables(value: str) -> list[str]:
    tables = list(dict.fromkeys(t.strip() for t in value.split(",") if t.strip()))
    unknown = [t for t in tables if t not in TABLES]
    if unknown or not tables:
        raise click.BadParameter(f"not TPC-H tables: {', '.join(unknown)}")
    return tables


def parse_bytes(value: str) -> int:
    """As tpchgen-cli's `--row-group-bytes`: KB, MB and GB are powers of 1000,
    K, M, G and KiB, MiB, GiB of 1024."""
    match = re.fullmatch(r"(\d+)([a-zA-Z]*)", value)
    if match is None or int(match[1]) == 0 or match[2].lower() not in _UNITS:
        raise click.BadParameter(f"not a byte count: {value}")
    return int(match[1]) * _UNITS[match[2].lower()]


def parse_compression(value: str) -> str:
    if _COMPRESSION.fullmatch(value) is None:
        raise click.BadParameter(f"not a compression tpchgen-cli supports: {value}")
    return value


def inputs(tables: list[str], parts: int) -> list[dict[str, Any]]:
    return [{"table": table, "part": part} for table in tables for part in range(1, parts + 1)]


@click.group()
def cli() -> None:
    """Generate TPC-H data as Parquet on AWS Lambda, with tpchgen-cli's generator."""


for _command in map_lambda.deploy.commands(SPEC):
    cli.add_command(_command)


@cli.command()
@click.option("-s", "--scale-factor", type=float, required=True, help="Scale factor to create.")
@click.option(
    "-T",
    "--tables",
    default=",".join(TABLES),
    show_default="all",
    callback=lambda _ctx, _param, value: parse_tables(value),
    help="Which tables to generate, comma-separated.",
)
@click.option(
    "-p",
    "--parts",
    type=click.IntRange(min=1),
    default=1,
    show_default=True,
    help="Split each table into N files, one Lambda invocation each.",
)
@click.option(
    "-c",
    "--compression",
    default="SNAPPY",
    show_default=True,
    callback=lambda _ctx, _param, value: parse_compression(value),
    help="Parquet compression, as tpchgen-cli's: SNAPPY, ZSTD(N), ...",
)
@click.option(
    "--row-group-bytes",
    default=None,
    callback=lambda _ctx, _param, value: None if value is None else parse_bytes(value),
    help="Approximate uncompressed size of each row group, such as 7MiB. [default: tpchgen-cli's]",
)
@click.option(
    "-o",
    "--output",
    required=True,
    help="Where to write, as s3://bucket/prefix/: a directory per table.",
)
@click.option(
    "--concurrency",
    type=click.IntRange(min=1),
    default=None,
    help="Invocations at once. [default: every part, at most 990, under Lambda's default "
    "limit of 1,000 concurrent executions]",
)
@click.option(
    "--local",
    is_flag=True,
    help=f"Against a `cargo lambda watch` at {map_lambda.LOCAL_ENDPOINT_URL}, which can "
    "also write to a file:// URL.",
)
def generate(
    scale_factor: float,
    tables: list[str],
    parts: int,
    compression: str,
    row_group_bytes: int | None,
    output: str,
    concurrency: int | None,
    local: bool,
) -> None:
    """Generate each part of each table in its own Lambda invocation."""
    constant_args = {
        "scale_factor": scale_factor,
        "parts": parts,
        "output": output,
        "compression": compression,
        "row_group_bytes": row_group_bytes,
    }
    todo = inputs(tables, parts)
    concurrency = concurrency or min(len(todo), 990)
    start = time.monotonic()
    files, size = asyncio.run(_generate(todo, constant_args, concurrency, local))
    elapsed = time.monotonic() - start
    click.echo(f"Wrote {files} files, {size / 1e9:.2f} GB, under {output} in {elapsed:.1f}s")


async def _generate(
    parts: list[dict[str, Any]], constant_args: dict[str, Any], concurrency: int, local: bool
) -> tuple[int, int]:
    files = size = 0
    with click.progressbar(length=len(parts), label="Generating") as bar:
        async for _, written in map_lambda.map_unordered(
            "generate",
            parts,
            input_key="part",
            constant_args=constant_args,
            concurrency=concurrency,
            endpoint_url=map_lambda.LOCAL_ENDPOINT_URL if local else None,
            project=None if local else PROJECT,
        ):
            if written["url"] is not None:
                files += 1
                size += written["bytes"]
            bar.update(1)
    return files, size
