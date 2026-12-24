# BCRA Data Pipeline

Data application que todos los días trae del Banco Central (BCRA) las cotizaciones de monedas
y las principales variables monetarias (reservas, dólar mayorista y minorista, BADLAR, base
monetaria, inflación), las guarda en Parquet, las carga en Redshift y arma un esquema estrella
con data marts listos para consultar.

Video de defensa: (https://drive.google.com/drive/u/0/folders/13pw4NhKlmDEwigD27ioR8wIHTktp6Zq4)

## Arquitectura

```
API Estadísticas Cambiarias ─┐
                             ├─► pandas ─► Parquet (staging) ─► Redshift raw ─► SQL ─► estrella + marts
API Estadísticas Monetarias ─┘
                    Airflow 3 (un DAG diario, incremental e idempotente) · Docker Compose
```

Las dos APIs son públicas y temporales: cada día hábil publican valores nuevos con su fecha.

## Cómo correrlo

Requisitos: Docker Desktop con al menos 4 GB de memoria.

```bash
cp .env.example .env        # completar con las credenciales de Redshift
docker compose up -d --build
```

Abrir http://localhost:8080 (entorno local, entra sin contraseña), activar el DAG `bcra_diario`
y mirar las corridas. Al activarlo corre un día por vez desde el 1/12/2026 (`catchup`).

Para correr un día puntual desde la terminal (igual que la corrida programada, la del 15
procesa los datos del 14):

```bash
make run DIA=2026-12-15
```

Tests y lint en la máquina (Python 3.12):

```bash
pip install -r requirements-dev.txt
make test
make lint
```

## Qué hace cada archivo

| Archivo | Qué hace |
|---|---|
| `dags/bcra_diario.py` | El DAG: orquesta extracción, validación, carga y modelado |
| `src/bcra/api.py` | Cliente de las dos APIs del BCRA, con el decorator `reintentar` |
| `src/bcra/transform.py` | Transformaciones en pandas: aplanar el JSON, limpiar textos, tipos, duplicados |
| `src/bcra/quality.py` | Controles de calidad que frenan el pipeline |
| `src/bcra/warehouse.py` | Conexión a Redshift, carga idempotente y ejecución de los `.sql` |
| `sql/01_tablas.sql` | Crea las tablas raw, las dimensiones y los hechos |
| `sql/02_dim_variable_scd2.sql` | Mantiene `dim_variable` como SCD tipo 2 |
| `sql/03_modelo.sql` | Pasa de raw al esquema estrella |
| `sql/04_marts.sql` | Vistas de consumo (data marts) |
| `tests/` | Tests unitarios de transformaciones y controles de calidad |
| `docker-compose.yml`, `Dockerfile` | Airflow 3 (LocalExecutor) con su base de metadatos |
| `.github/workflows/ci.yml` | CI: ruff, pytest y gitleaks en cada Pull Request |
| `Makefile` | Atajos: `make up`, `make run`, `make test`, `make lint` |

## El DAG

```
extraer_cotizaciones ─┐
extraer_variables    ─┼─► validar_calidad ─┐
extraer_catalogo     ─┘                    ├─► cargar_raw ─► modelar
crear_tablas ──────────────────────────────┘
```

- **Incremental**: cada corrida usa `data_interval_start` (nunca `today()`). Las cotizaciones se
  piden solo para el día de la corrida.
- **Ventana hacia atrás en las variables**: el BCRA publica algunas series con uno o dos días de
  demora (las reservas del lunes aparecen el miércoles). Por eso las variables se piden para el
  día de la corrida y los 7 anteriores. Sin eso, esos valores no llegarían nunca.
- **Idempotente**: la carga borra la ventana de la corrida y la vuelve a insertar, todo en una
  transacción. Correr dos veces el mismo día deja exactamente las mismas filas.
- **Días no hábiles**: la API devuelve vacío; el pipeline corre igual y no carga nada.
- Los DataFrames no viajan por XCom: cada tarea deja un Parquet y pasa solo la ruta.

## Modelo de datos

Capa **raw** (el dato como llegó): `raw_cotizaciones`, `raw_variables`, `raw_catalogo_variables`.

Capa **modelo** (esquema estrella):

| Tabla | Granularidad |
|---|---|
| `fact_cotizacion` | una fila por moneda y por día |
| `fact_variable` | una fila por variable monetaria y por día |
| `dim_moneda` | una fila por moneda |
| `dim_variable` | una fila por **versión** de cada variable (SCD tipo 2) |
| `dim_fecha` | una fila por día con datos |

**SCD2 en `dim_variable`**: si el BCRA cambia la descripción, la unidad o la periodicidad de una
variable, la versión vigente se cierra (`valido_hasta`, `es_actual = false`) y se abre una nueva
con otra `variable_sk`. Los hechos apuntan a la versión que regía en su fecha. Para verlo
funcionar: cambiar a mano una descripción en `dim_variable` y volver a correr el DAG.

**Data marts**: `mart_dolar_diario` (oficial, mayorista, minorista y variación diaria) y
`mart_ultima_cotizacion` (último valor de cada moneda).

## Decisiones de diseño

- **Airflow 3** con LocalExecutor: alcanza para este volumen y evita Redis y workers.
- **Dos APIs del BCRA** en vez de una: cotizaciones por moneda (Cambiarias) y series monetarias
  (Monetarias) tienen formatos distintos y se juntan en el mart del dólar.
- **ELT en capas**: pandas solo aplana y limpia; el modelado se hace con SQL en el warehouse,
  así se puede rehacer el modelo sin volver a llamar a la API.
- **Staging en Parquet en un volumen local** (`data/staging/<conjunto>/<día>.parquet`) y no en S3,
  para que el proyecto se levante sin una cuenta de AWS propia. Son pocas filas por día, por eso
  la carga a Redshift es un `INSERT` de varias filas y no un `COPY`.
- **Borrar e insertar** para la idempotencia, porque Redshift no tiene `ON CONFLICT`.
- **Credenciales por variables de entorno** (`.env`, fuera del repo) y gitleaks en el CI.
- La fecha de vigencia del SCD2 es la del día en que se detecta el cambio: el catálogo del BCRA
  no informa cuándo cambió.

## Parámetros sin tocar código (Airflow Variables)

Desde la UI, en Admin > Variables:

| Variable | Por defecto | Para qué |
|---|---|---|
| `bcra_variables` | `[1, 4, 5, 7, 15, 27, 28]` | Ids de las variables monetarias a traer |
| `bcra_dias_hacia_atras` | `7` | Días anteriores que se vuelven a pedir en cada corrida |

## Calidad

`validar_calidad` frena el pipeline antes de cargar si encuentra nulos en las claves, filas
duplicadas por clave o cotizaciones negativas. Si falla, nada llega a Redshift.

## Extras implementados

| Extra | Dónde está |
|---|---|
| Tabla SCD2 | `dim_variable`, mantenida por `sql/02_dim_variable_scd2.sql` |
| Esquema estrella | `fact_cotizacion` y `fact_variable` con `dim_moneda`, `dim_variable` y `dim_fecha` (`sql/01_tablas.sql`, `sql/03_modelo.sql`) |
| ELT en capas | Tablas `raw_*` con el dato crudo y, después, el modelo armado con SQL en el warehouse |
| Múltiples fuentes | API de Estadísticas Cambiarias y API de Estadísticas Monetarias, unidas en `mart_dolar_diario` |
| Data marts | Vistas `mart_dolar_diario` y `mart_ultima_cotizacion` (`sql/04_marts.sql`) |
| Checks de calidad propios | `src/bcra/quality.py`: nulos, duplicados y negativos; la tarea `validar_calidad` frena el DAG |
| Airflow Variables | `bcra_variables` y `bcra_dias_hacia_atras`, leídas en `dags/bcra_diario.py` |
| Múltiples PRs | Un Pull Request por etapa, cada uno con descripción y CI en verde |
| Docstrings | En todos los módulos y funciones; el CI los exige con las reglas `D` de ruff (`pyproject.toml`) |
| Makefile | `make up`, `make down`, `make run`, `make test`, `make lint` |
| Linting en CI | `ruff check .` en `.github/workflows/ci.yml` |
| Decorators | `reintentar` en `src/bcra/api.py`: reintenta las llamadas a la API con espera creciente |
| Secret scanning | gitleaks en cada Pull Request (`.github/workflows/ci.yml`) |
