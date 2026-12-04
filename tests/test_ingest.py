import pytest

from pipeline.ingest import parse

HEADER = "market_id,market,countryiso3,admin1,admin2,latitude,longitude\n"
ROW = "112,Barisal Division,BGD,Barisal,Barisal,22.7,90.37\n"


def test_reads_and_types_columns():
    df = parse(HEADER + ROW, "markets")
    assert len(df) == 1 and df.market_id[0] == 112 and df.latitude[0] == 22.7


def test_drops_hxl_tag_row():
    hxl = "#loc+market+code,#loc+market+name,#country+code,#adm1+name,#adm2+name,#geo+lat,#geo+lon\n"
    assert len(parse(HEADER + hxl + ROW, "markets")) == 1


def test_stops_when_a_column_changes():
    with pytest.raises(ValueError, match="columns changed"):
        parse(HEADER.replace("latitude", "lat") + ROW, "markets")
