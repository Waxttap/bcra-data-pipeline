"""DAG diario: BCRA -> Parquet (staging) -> Redshift (raw) -> esquema estrella y marts."""

import os
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from airflow.sdk import Variable, dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from bcra import api, quality, transform, warehouse

ZONA = "America/Argentina/Buenos_Aires"
STAGING = Path(os.environ.get("STAGING_DIR", "/opt/airflow/data/staging"))
# Valores por defecto de las Airflow Variables (se cambian desde la UI: Admin > Variables).
VARIABLES_POR_DEFECTO = [1, 4, 5, 7, 15, 27, 28]
DIAS_HACIA_ATRAS_POR_DEFECTO = 7


def _ventana(inicio_intervalo: datetime) -> tuple[date, date]:
    """Devuelve (desde, dia): el día de la corrida y cuántos días atrás se vuelven a pedir.

    El BCRA publica algunas variables con uno o dos días de demora (ej. reservas), por eso
    las variables se piden con una ventana hacia atrás. La carga idempotente absorbe lo repetido.
    """
    dia = inicio_intervalo.in_timezone(ZONA).date()
    atras = int(Variable.get("bcra_dias_hacia_atras", default=DIAS_HACIA_ATRAS_POR_DEFECTO))
    return dia - timedelta(days=atras), dia


def _guardar(df: pd.DataFrame, conjunto: str, dia: date) -> str:
    """Guarda el DataFrame en Parquet (staging) y devuelve la ruta, que viaja por XCom."""
    ruta = STAGING / conjunto / f"{dia}.parquet"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ruta, index=False)
    return str(ruta)


@dag(
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone=ZONA),
    start_date=datetime(2026, 12, 1),
    catchup=True,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
    tags=["bcra"],
)
def bcra_diario():
    """Orquesta extracción, validación, carga y modelado de un día."""

    @task
    def crear_tablas() -> None:
        """Crea las tablas en Redshift si todavía no existen."""
        warehouse.ejecutar_sql("01_tablas.sql")

    @task
    def extraer_cotizaciones(data_interval_start=None) -> str:
        """Pide las cotizaciones del día de la corrida y las deja en Parquet."""
        _, dia = _ventana(data_interval_start)
        return _guardar(transform.cotizaciones_a_df(api.cotizaciones(dia)), "cotizaciones", dia)

    @task
    def extraer_variables(data_interval_start=None) -> str:
        """Pide las variables monetarias de la ventana de la corrida y las deja en Parquet."""
        desde, dia = _ventana(data_interval_start)
        ids = Variable.get("bcra_variables", default=VARIABLES_POR_DEFECTO, deserialize_json=True)
        series = [serie for i in ids for serie in api.serie_variable(int(i), desde, dia)]
        return _guardar(transform.variables_a_df(series), "variables", dia)

    @task
    def extraer_catalogo(data_interval_start=None) -> str:
        """Baja el catálogo de variables (dimensión chica: carga completa)."""
        _, dia = _ventana(data_interval_start)
        ids = Variable.get("bcra_variables", default=VARIABLES_POR_DEFECTO, deserialize_json=True)
        df = transform.catalogo_a_df(api.catalogo_variables(), [int(i) for i in ids])
        return _guardar(df, "catalogo", dia)

    @task
    def validar_calidad(cotizaciones: str, variables: str, catalogo: str) -> None:
        """Frena el pipeline si hay nulos, duplicados o valores negativos."""
        quality.validar(pd.read_parquet(cotizaciones), "cotizaciones",
                        ["fecha", "codigo_moneda"], ("tipo_cotizacion", "tipo_pase"))
        quality.validar(pd.read_parquet(variables), "variables", ["fecha", "id_variable"])
        quality.validar(pd.read_parquet(catalogo), "catalogo", ["id_variable"])

    @task
    def cargar_raw(cotizaciones: str, variables: str, catalogo: str,
                   data_interval_start=None) -> dict:
        """Carga los Parquet a la capa raw de Redshift, reemplazando la ventana de la corrida."""
        desde, dia = _ventana(data_interval_start)
        return {
            "cotizaciones": warehouse.reemplazar(
                "raw_cotizaciones", pd.read_parquet(cotizaciones), dia, dia),
            "variables": warehouse.reemplazar(
                "raw_variables", pd.read_parquet(variables), desde, dia),
            "catalogo": warehouse.reemplazar(
                "raw_catalogo_variables", pd.read_parquet(catalogo)),
        }

    @task
    def modelar(data_interval_start=None) -> None:
        """Transforma en el warehouse con SQL: SCD2, esquema estrella y data marts."""
        desde, dia = _ventana(data_interval_start)
        warehouse.ejecutar_sql("02_dim_variable_scd2.sql")
        warehouse.ejecutar_sql("03_modelo.sql", {"desde": desde, "hasta": dia})
        warehouse.ejecutar_sql("04_marts.sql")

    archivos = [extraer_cotizaciones(), extraer_variables(), extraer_catalogo()]
    carga = cargar_raw(*archivos)
    [crear_tablas(), validar_calidad(*archivos)] >> carga >> modelar()


bcra_diario()
