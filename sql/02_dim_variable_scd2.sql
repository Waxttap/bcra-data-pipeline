-- SCD tipo 2 sobre el catálogo de variables.
-- Paso 1: cerrar la versión vigente de las variables cuyo catálogo cambió.
UPDATE dim_variable
SET valido_hasta = CURRENT_DATE, es_actual = FALSE
FROM raw_catalogo_variables r
WHERE dim_variable.id_variable = r.id_variable
  AND dim_variable.es_actual
  AND (dim_variable.descripcion <> r.descripcion
       OR dim_variable.categoria <> r.categoria
       OR dim_variable.tipo_serie <> r.tipo_serie
       OR dim_variable.periodicidad <> r.periodicidad
       OR dim_variable.unidad <> r.unidad
       OR dim_variable.moneda <> r.moneda);

-- Paso 2: abrir una versión para las que no tienen vigente (nuevas o recién cerradas).
-- La primera versión de una variable vale "desde siempre" para cubrir los datos históricos.
INSERT INTO dim_variable (id_variable, descripcion, categoria, tipo_serie, periodicidad, unidad,
                          moneda, valido_desde, valido_hasta, es_actual)
SELECT r.id_variable, r.descripcion, r.categoria, r.tipo_serie, r.periodicidad, r.unidad, r.moneda,
       CASE WHEN anteriores.id_variable IS NULL THEN DATE '1900-01-01' ELSE CURRENT_DATE END,
       DATE '9999-12-31',
       TRUE
FROM raw_catalogo_variables r
LEFT JOIN dim_variable vigente
       ON vigente.id_variable = r.id_variable AND vigente.es_actual
LEFT JOIN (SELECT DISTINCT id_variable FROM dim_variable) anteriores
       ON anteriores.id_variable = r.id_variable
WHERE vigente.id_variable IS NULL;
