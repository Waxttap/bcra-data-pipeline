"""Tests unitarios de las transformaciones (no usan red ni base de datos)."""

from datetime import date

from bcra import transform


def test_cotizaciones_aplana_limpia_y_saca_duplicados():
    resultado = {"fecha": "2026-12-14", "detalle": [
        {"codigoMoneda": "usd ", "descripcion": "DOLAR  E.E.U.U.\xa0",
         "tipoPase": 0.0, "tipoCotizacion": 1629.0},
        {"codigoMoneda": "USD", "descripcion": "repetida", "tipoPase": 0.0, "tipoCotizacion": 1.0},
        {"codigoMoneda": "EUR", "descripcion": "EURO", "tipoPase": 1.07, "tipoCotizacion": 1750.2},
    ]}
    df = transform.cotizaciones_a_df(resultado)
    assert list(df.columns) == transform.COLUMNAS_COTIZACIONES
    assert df["codigo_moneda"].tolist() == ["USD", "EUR"]
    assert df.loc[0, "descripcion"] == "DOLAR E.E.U.U."
    assert df.loc[0, "fecha"] == date(2026, 12, 14)


def test_cotizaciones_dia_no_habil_devuelve_tabla_vacia():
    df = transform.cotizaciones_a_df({"fecha": None, "detalle": []})
    assert df.empty
    assert list(df.columns) == transform.COLUMNAS_COTIZACIONES


def test_variables_una_fila_por_variable_y_fecha():
    series = [
        {"idVariable": 1, "detalle": [{"fecha": "2026-12-14", "valor": 49734.0},
                                      {"fecha": "2026-12-11", "valor": 49688.0}]},
        {"idVariable": 5, "detalle": []},
    ]
    df = transform.variables_a_df(series)
    assert len(df) == 2
    assert df["fecha"].tolist() == [date(2026, 12, 11), date(2026, 12, 14)]
    assert df["id_variable"].tolist() == [1, 1]


def test_catalogo_filtra_ids_y_limpia_textos():
    catalogo = [
        {"idVariable": 8, "descripcion": "Tasa TM20\xa0", "categoria": "Principales Variables",
         "tipoSerie": "Tasa de interés", "periodicidad": "D", "unidadExpresion": "En %",
         "moneda": None},
        {"idVariable": 99, "descripcion": "Otra", "categoria": "x", "tipoSerie": "x",
         "periodicidad": "D", "unidadExpresion": "x", "moneda": "ML"},
    ]
    df = transform.catalogo_a_df(catalogo, [8])
    assert df["id_variable"].tolist() == [8]
    assert df.loc[0, "descripcion"] == "Tasa TM20"
    assert df.loc[0, "moneda"] == ""
