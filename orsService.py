import openrouteservice
import asyncio
from typing import Any, Optional
import os
import openrouteservice
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("ORS_API_KEY")
client = openrouteservice.Client(key=api_key)


def areas_bloqueadas_validadas(areas_raw: list) -> list[dict[str, float]]:
    """ Valida y normaliza las áreas bloqueadas """
    areas_validas = []
    for i, area in enumerate(areas_raw):
        # Si vienen como tupla (latmin, lonmin, latmax, lonmax)
        if isinstance(area, tuple):
            latmin, lonmin, latmax, lonmax = area
        else: # Si ya vienen como diccionario
            latmin, lonmin, latmax, lonmax = area['latmin'], area['lonmin'], area['latmax'], area['lonmax']
            
        areas_validas.append({
            "latmin": min(latmin, latmax),
            "lonmin": min(lonmin, lonmax),
            "latmax": max(latmin, latmax),
            "lonmax": max(lonmin, lonmax),
        })
    return areas_validas

def _areas_a_multipolygon_geojson(areas: list[dict[str, float]]) -> dict[str, Any]:
    """ Convierte rectángulos en el formato MultiPolygon que ORS exige """
    multipoly_coords = []
    for area in areas:
        ring = [
            [area["lonmin"], area["latmin"]], # SW
            [area["lonmax"], area["latmin"]], # SE
            [area["lonmax"], area["latmax"]], # NE
            [area["lonmin"], area["latmax"]], # NW
            [area["lonmin"], area["latmin"]], # Cerrar polígono
        ]
        multipoly_coords.append([ring])
    return {"type": "MultiPolygon", "coordinates": multipoly_coords}

def obtener_ruta_ors(amb, destino_lat: float, destino_lon: float, solo_tiempo=False, suavizado = False, areasbloqueadas = None):

    areas_list = areas_bloqueadas_validadas(areasbloqueadas or [])
    coords = ((amb.lon, amb.lat), (destino_lon, destino_lat))

    params = {
        'coordinates': coords,
        'profile': 'driving-car',
        'format': 'geojson',
        'preference': 'fastest'
    }

    if areas_list:
        params['options'] = {'avoid_polygons': _areas_a_multipolygon_geojson(areas_list)}

    try:
        routes = client.directions(**params)
      
        if solo_tiempo:
            route_summary = routes['features'][0]['properties']['segments'][0]
            return True, {
                'duration': route_summary['duration'],
                'distance': route_summary['distance']
            }
        else:
            puntos = routes['features'][0]['geometry']['coordinates']

            # Suavizado de curvas
            if suavizado and len(puntos) > 10:
                puntos = [puntos[i] for i in range(len(puntos)) if i % 2 == 0 or i == len(puntos)-1]
                print(f"✨ Ruta suavizada para {amb.id}")

            amb.ruta_puntos = puntos
            amb.indice_ruta = 0
            amb.dest_lat = destino_lat
            amb.dest_lon = destino_lon
            
            msg = "evitando cortes" if areas_list else "ruta normal"
            print(f"✅ Ruta real ({len(puntos)} puntos) para {amb.id} ({msg})")
            return True, None
          
    except Exception as e:
        print(f"❌ ORS error {amb.id}: {e}")
      
        if not solo_tiempo:
            # Fallback: Ruta de emergencia (línea recta)
            # Nota: Si la API falla por las restricciones, podrías intentar 
            # llamar a la función de nuevo con areasbloqueadas=None
            pasos = 40
            puntos_emergencia = []
            for i in range(pasos + 1):
                ratio = i / pasos
                lon_i = amb.lon + (destino_lon - amb.lon) * ratio
                lat_i = amb.lat + (destino_lat - amb.lat) * ratio
                puntos_emergencia.append([lon_i, lat_i])
          
            amb.ruta_puntos = puntos_emergencia
            amb.indice_ruta = 0
            amb.dest_lat = destino_lat
            amb.dest_lon = destino_lon
      
        return False, None