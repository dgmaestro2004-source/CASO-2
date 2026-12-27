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
    df = pd.concat([df_madrid, df_londres], ignore_index=True)

    # Registrar el total de filas antes de la limpieza
    registros_iniciales = len(df)

    # 1. Reemplazar comas por puntos en las columnas de métricas (decimales con coma)
    cols_unidades = ['metrics.temperature.unit', 'metrics.precipitation.unit']
    cols_metricas = df.columns[
        df.columns.str.startswith('metrics.') & ~df.columns.isin(cols_unidades)
    ]
    df[cols_metricas] = df[cols_metricas].replace(',', '.', regex=True)

    # 2. Identificar las columnas numéricas (todas salvo 'city' y las unidades)
    cols_excluir = ['city'] + cols_unidades
    cols_numericas = df.columns.difference(cols_excluir)

    # 3. Convertir columnas numéricas a float/int; los valores inválidos pasan a NaN
    df[cols_numericas] = df[cols_numericas].apply(pd.to_numeric, errors='coerce')

    # 4. Reemplazar el valor sentinela -999.0 por valores nulos (NaN)
    df[cols_numericas] = df[cols_numericas].replace(-999.0, float('nan'))

    # 5. Eliminar registros duplicados por combinación de 'city', 'year' y 'month'
    df = df.drop_duplicates(subset=['city', 'year', 'month'], keep='first')

    # 6. Ordenar cronológicamente por 'city', 'year' y 'month' y reiniciar el índice
    df = df.sort_values(by=['city', 'year', 'month']).reset_index(drop=True)

    # 7. Conversión vectorizada de unidades (F -> C y inches -> mm)
    # Temperaturas: solo las filas cuya unidad sea 'F'
    cols_temp = [
        'metrics.temperature.max',
        'metrics.temperature.avg',
        'metrics.temperature.min',
    ]
    mask_f = df['metrics.temperature.unit'] == 'F'
    df.loc[mask_f, cols_temp] = (df.loc[mask_f, cols_temp] - 32) * 5 / 9
    df.loc[mask_f, 'metrics.temperature.unit'] = 'C'

    # Precipitación: solo las filas cuya unidad sea 'inches'
    mask_in = df['metrics.precipitation.unit'] == 'inches'
    df.loc[mask_in, 'metrics.precipitation.avg'] = (
        df.loc[mask_in, 'metrics.precipitation.avg'] * 25.4
    )
    df.loc[mask_in, 'metrics.precipitation.unit'] = 'mm'

    # Generar informe de limpieza en informe_limpieza.txt
    registros_finales = len(df)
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

    print(df.head())
    print(df.tail())
    print("\n" + informe)

except requests.exceptions.RequestException as e:
    print(f'Error en la petición: {e}')