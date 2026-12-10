import click
import pytest

from tpchgen_lambda.cli import inputs, parse_bytes, parse_compression, parse_tables


def test_parse_bytes_as_tpchgen_cli():
    assert parse_bytes("8000000") == 8_000_000
    assert parse_bytes("8MB") == 8_000_000
    assert parse_bytes("7MiB") == 7 << 20
    assert parse_bytes("512k") == 512 << 10


@pytest.mark.parametrize("value", ["0", "-1", "7XB", "MB"])
def test_parse_bytes_refuses(value):
    with pytest.raises(click.BadParameter):
        parse_bytes(value)


def test_parse_tables_keeps_order_without_repeats():
    assert parse_tables("orders,lineitem,orders") == ["orders", "lineitem"]


def test_parse_tables_refuses_unknown():
    with pytest.raises(click.BadParameter):
        parse_tables("lineitems")


def test_parse_compression():
    assert parse_compression("ZSTD(1)") == "ZSTD(1)"
    with pytest.raises(click.BadParameter):
        parse_compression("ZSTD")


def test_inputs_are_each_part_of_each_table():
    assert inputs(["nation", "lineitem"], 2) == [
        {"table": "nation", "part": 1},
        {"table": "nation", "part": 2},
        {"table": "lineitem", "part": 1},
        {"table": "lineitem", "part": 2},
    ]
