# app.py
# -*- coding: utf-8 -*-
from flask import Flask, jsonify, request
import requests
import pandas as pd
import io
import warnings

warnings.filterwarnings("ignore")
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # permite todas las solicitudes desde cualquier origen

# --- Funciones principales ---

def get_time_series(start_date, end_date, latitude, longitude, variable):
    base_url = "https://hydro1.gesdisc.eosdis.nasa.gov/daac-bin/access/timeseries.cgi"
    query_parameters = {
        "variable": variable,
        "type": "asc2",
        "location": f"GEOM:POINT({longitude}, {latitude})",
        "startDate": start_date,
        "endDate": end_date,
    }

    full_url = base_url + "?" + "&".join(
        ["{}={}".format(key, requests.utils.quote(query_parameters[key])) for key in query_parameters]
    )

    iteration = 0
    done = False
    while not done and iteration < 5:
        r = requests.get(full_url)
        if r.status_code == 200:
            done = True
        else:
            import time
            time.sleep(1)
            iteration += 1

    if not done:
        raise Exception(f"Error {r.status_code} en URL {full_url}: {r.text}")

    return r.text

def parse_time_series(ts_str):
    lines = ts_str.split("\n")
    df = pd.read_table(io.StringIO(ts_str), sep="\t", names=["time", "data"], header=10, parse_dates=["time"])
    df = df.dropna(subset=['time', 'data'])
    return df

# --- Ruta principal de la API ---
@app.route('/clima', methods=['GET'])
def clima():
    """
    Parámetros esperados por query string:
    start_date: 'YYYY-MM-DDTHH'
    end_date: 'YYYY-MM-DDTHH'
    lat: float
    lon: float
    """
    start_date = request.args.get('start_date', '2025-09-15T00')
    end_date = request.args.get('end_date', '2025-09-20T00')
    latitude = float(request.args.get('lat', 25.68))
    longitude = float(request.args.get('lon', -100.31))

    VARIABLES = {
        "Tair": "NLDAS2:NLDAS_FORA0125_H_v2.0:Tair",
        "Qair": "NLDAS2:NLDAS_FORA0125_H_v2.0:Qair",
        "Wind_E": "NLDAS2:NLDAS_FORA0125_H_v2.0:Wind_E",
        "Wind_N": "NLDAS2:NLDAS_FORA0125_H_v2.0:Wind_N",
        "PSurf": "NLDAS2:NLDAS_FORA0125_H_v2.0:PSurf",
        "Rainf": "NLDAS2:NLDAS_FORA0125_H_v2.0:Rainf",
        "LWdown": "NLDAS2:NLDAS_FORA0125_H_v2.0:LWdown",
    }

    df_clima_completo = None

    for var_name, var_id in VARIABLES.items():
        raw_ts = get_time_series(start_date, end_date, latitude, longitude, var_id)
        df_data = parse_time_series(raw_ts)
        df_data = df_data.rename(columns={'data': var_name})

        if df_clima_completo is None:
            df_clima_completo = df_data
        else:
            df_clima_completo = pd.merge(df_clima_completo, df_data, on='time', how='inner')

    df_clima_completo = df_clima_completo.set_index('time')
    start_dt = pd.to_datetime(start_date.split('T')[0])
    end_dt = pd.to_datetime(end_date.split('T')[0])
    num_dias = (end_dt - start_dt).days

    if num_dias <= 1:
        df_resultado = df_clima_completo.reset_index()
    else:
        df_muestra_diaria = df_clima_completo.between_time('12:00', '12:00')
        df_resultado = df_muestra_diaria.reset_index()

    # Convertimos a JSON para la API
    resultado_json = df_resultado.to_dict(orient='records')
    return jsonify({
        "start_date": start_date,
        "end_date": end_date,
        "latitude": latitude,
        "longitude": longitude,
        "num_days": num_dias,
        "data": resultado_json
    })

if __name__ == '__main__':
    app.run(debug=True)
