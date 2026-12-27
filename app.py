import os
import requests
import pandas as pd

url_mad = "https://meteometrics.rlopez.org/historical-data/MAD"
url_lon = "https://meteometrics.rlopez.org/historical-data/LON"

try:
    # Realiza la petición para Madrid
    response = requests.get(url_mad)
    response.raise_for_status()
    raw_data_madrid = response.json()

    # Realiza la petición para Londres
    response = requests.get(url_lon)
    response.raise_for_status()
    raw_data_londres = response.json()

    # Normalizar con json_normalize y añadir columna 'city'
    df_madrid = pd.json_normalize(raw_data_madrid)
    df_madrid['city'] = 'Madrid'

    df_londres = pd.json_normalize(raw_data_londres)
    df_londres['city'] = 'Londres'

    # Unificar ambos DataFrames en uno solo
    df_total = pd.concat([df_madrid, df_londres], ignore_index=True)

    # Registrar el total de filas antes de la limpieza
    registros_iniciales = len(df_total)

    # 1. Reemplazar comas por puntos en las columnas de métricas (decimales con coma)
    cols_unidades = ['metrics.temperature.unit', 'metrics.precipitation.unit']
    cols_metricas = df_total.columns[
        df_total.columns.str.startswith('metrics.') & ~df_total.columns.isin(cols_unidades)
    ]
    df_total[cols_metricas] = df_total[cols_metricas].replace(',', '.', regex=True)

    # 2. Identificar las columnas numéricas (todas salvo 'city' y las unidades)
    cols_excluir = ['city'] + cols_unidades
    cols_numericas = df_total.columns.difference(cols_excluir)

    # 3. Convertir columnas numéricas a float/int; los valores inválidos pasan a NaN
    df_total[cols_numericas] = df_total[cols_numericas].apply(pd.to_numeric, errors='coerce')

    # 4. Reemplazar el valor sentinela -999.0 por valores nulos (NaN)
    df_total[cols_numericas] = df_total[cols_numericas].replace(-999.0, float('nan'))

    # 5. Eliminar registros duplicados por combinación de 'city', 'year' y 'month'
    df_total = df_total.drop_duplicates(subset=['city', 'year', 'month'], keep='first')

    # 6. Ordenar cronológicamente por 'city', 'year' y 'month' y reiniciar el índice
    df_total = df_total.sort_values(by=['city', 'year', 'month']).reset_index(drop=True)

    # 7. Conversión vectorizada de unidades (F -> C y inches -> mm)
    # Temperaturas: solo las filas cuya unidad sea 'F'
    cols_temp = [
        'metrics.temperature.max',
        'metrics.temperature.avg',
        'metrics.temperature.min',
    ]
    mask_f = df_total['metrics.temperature.unit'] == 'F'
    df_total.loc[mask_f, cols_temp] = (df_total.loc[mask_f, cols_temp] - 32) * 5 / 9
    df_total.loc[mask_f, 'metrics.temperature.unit'] = 'C'

    # Precipitación: solo las filas cuya unidad sea 'inches'
    mask_in = df_total['metrics.precipitation.unit'] == 'inches'
    df_total.loc[mask_in, 'metrics.precipitation.avg'] = (
        df_total.loc[mask_in, 'metrics.precipitation.avg'] * 25.4
    )
    df_total.loc[mask_in, 'metrics.precipitation.unit'] = 'mm'

    # Generar informe de limpieza en informe_limpieza.txt
    registros_finales = len(df_total)
    registros_borrados = registros_iniciales - registros_finales

    informe = (
        "INFORME DE LIMPIEZA DE DATOS METEOROLÓGICOS\n"
        "===========================================\n"
        f"Número de registros iniciales: {registros_iniciales}\n"
        f"Número de registros borrados:  {registros_borrados}\n"
        f"Número de registros finales:   {registros_finales}\n"
    )
    with open('informe_limpieza.txt', 'w', encoding='utf-8') as f:
        f.write(informe)

    # --- ENRIQUECIMIENTO DE DATOS (VECTORIZADO) ---

    # 1. Oscilación térmica: diferencia entre temperatura máxima y mínima
    df_total['thermal_range'] = (
        df_total['metrics.temperature.max'] - df_total['metrics.temperature.min']
    )

    # 2. Precipitación acumulada anual: suma acumulada (cumsum) por ciudad y año
    df_total['cumulative_rain_year'] = (
        df_total.groupby(['city', 'year'])['metrics.precipitation.avg'].cumsum()
    )

    # --- KPIs (INDICADORES CLAVE DE RENDIMIENTO) ---

    # 3. Índice de estrés térmico: combina temperatura máxima con falta de lluvia
    #    (+1 en el denominador evita la división entre cero cuando no hay lluvia)
    df_total['kpi.heat_stress_index'] = (
        df_total['metrics.temperature.max'] / (df_total['metrics.precipitation.avg'] + 1)
    )

    # 4. Anomalía térmica (Z-score): desviación de la media mensual respecto a la ciudad
    media_ciudad = df_total.groupby('city')['metrics.temperature.avg'].transform('mean')
    std_ciudad = df_total.groupby('city')['metrics.temperature.avg'].transform('std')
    df_total['kpi.temp_zscore'] = (
        df_total['metrics.temperature.avg'] - media_ciudad
    ) / std_ciudad

    # --- REPORTES AGREGADOS ---

    # 5. Resumen por ciudad: temperatura media histórica y lluvia total acumulada
    resumen_ciudad = df_total.groupby('city', as_index=False).agg(
        temp_media_historica=('metrics.temperature.avg', 'mean'),
        lluvia_total=('metrics.precipitation.avg', 'sum'),
    )

    # 6. Resumen anual: temperatura máxima y mínima absolutas por año y ciudad
    resumen_anual = df_total.groupby(['city', 'year'], as_index=False).agg(
        temp_max_absoluta=('metrics.temperature.max', 'max'),
        temp_min_absoluta=('metrics.temperature.min', 'min'),
    )

    # --- GUARDADO EN FORMATO PARQUET (PYARROW) ---

    # Crear la carpeta 'data' si no existe
    os.makedirs('data', exist_ok=True)

    # Guardar df_total y ambos resúmenes en formato Parquet usando PyArrow
    df_total.to_parquet('data/df_total.parquet', engine='pyarrow', index=False)
    resumen_ciudad.to_parquet('data/resumen_ciudad.parquet', engine='pyarrow', index=False)
    resumen_anual.to_parquet('data/resumen_anual.parquet', engine='pyarrow', index=False)

    print(df_total.head())
    print(df_total.tail())
    print("\n" + informe)
    print("\nRESUMEN POR CIUDAD")
    print("==================")
    print(resumen_ciudad)
    print("\nRESUMEN ANUAL POR CIUDAD")
    print("========================")
    print(resumen_anual)
    print("\nArchivos Parquet guardados correctamente en la carpeta 'data'.")

except requests.exceptions.RequestException as e:
    print(f'Error en la petición: {e}')