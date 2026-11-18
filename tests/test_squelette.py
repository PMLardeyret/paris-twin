import polars as pl
import pyarrow as pa

import pipeline


def test_polars_arrow_aller_retour():
    df = pl.DataFrame({"arc": [1, 2], "debit": [10.0, 20.0]})
    table = df.to_arrow()
    assert isinstance(table, pa.Table)
    assert pl.from_arrow(table).equals(df)
    assert pipeline.__doc__
