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

    print(df.head())
    print(df.tail())

except requests.exceptions.RequestException as e:
    print(f'Error en la petición: {e}')