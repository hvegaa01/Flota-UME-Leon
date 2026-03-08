from pydantic import BaseModel
from typing import List, Dict
from fastapi import HTTPException


areasbloqueadasglobal: List[Dict] = []


class Punto(BaseModel):
    lat: float
    lon: float


class Restriccion(BaseModel):
    nombre: str
    latmin: float
    lonmin: float
    latmax: float
    lonmax: float
    descripcion: str = ""
    puntos: List[Punto] = []


def crearrestriccion(restriccion: Restriccion) -> Dict:
    latmin = restriccion.latmin
    lonmin = restriccion.lonmin
    latmax = restriccion.latmax
    lonmax = restriccion.lonmax

    if restriccion.puntos:
        if len(restriccion.puntos) < 3:
            raise HTTPException(status_code=400, detail="Una zona por puntos requiere al menos 3 vértices")

        latitudes = [p.lat for p in restriccion.puntos]
        longitudes = [p.lon for p in restriccion.puntos]
        latmin = min(latitudes)
        latmax = max(latitudes)
        lonmin = min(longitudes)
        lonmax = max(longitudes)
    elif latmin > latmax or lonmin > lonmax:
        raise HTTPException(status_code=400, detail="Coordenadas inválidas (min > max)")

    for area in areasbloqueadasglobal:
        if area["nombre"] == restriccion.nombre:
            raise HTTPException(status_code=409, detail=f"{restriccion.nombre} ya existe")

    nueva = {
        "nombre": restriccion.nombre,
        "latmin": latmin,
        "lonmin": lonmin,
        "latmax": latmax,
        "lonmax": lonmax,
        "descripcion": restriccion.descripcion,
        "puntos": [{"lat": p.lat, "lon": p.lon} for p in restriccion.puntos],
    }
    areasbloqueadasglobal.append(nueva)
    return {"success": True, "total": len(areasbloqueadasglobal), "restriccion": nueva}


def listarrestricciones() -> Dict:
    return {"total": len(areasbloqueadasglobal), "areas": areasbloqueadasglobal}


def eliminarrestriccion(nombre: str) -> Dict:
    global areasbloqueadasglobal
    inicial = len(areasbloqueadasglobal)
    areasbloqueadasglobal = [a for a in areasbloqueadasglobal if a["nombre"] != nombre]
    if len(areasbloqueadasglobal) == inicial:
        raise HTTPException(status_code=404, detail=f"{nombre} no encontrada")
    return {"eliminada": nombre, "total": len(areasbloqueadasglobal)}


def obtenerareasparaors():
    """
    Formato esperado por tu orsService: lista de tuplas (latmin, lonmin, latmax, lonmax)
    """
    return [(a["latmin"], a["lonmin"], a["latmax"], a["lonmax"]) for a in areasbloqueadasglobal]
