from fastapi import FastAPI, Body, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn, asyncio
from ambulancia import flota_ambulancias, crear_ambulancia, simular_telemetria, ZONAS_LEON
from restriccion import (
    Restriccion, 
    crearrestriccion, 
    listarrestricciones, 
    eliminarrestriccion, 
    obtenerareasparaors
)
from pydantic import BaseModel
from math import isclose


from orsService import obtener_ruta_ors



# source venv/bin/activate
# uvicorn main:app --reload --host 0.0.0.0 --port 8000
# http://localhost:8000/static/index.html
# http://127.0.0.1:8000/docs#/default
# http://127.0.0.1:8000/


# Ejemplo de Restriccion de calle:

# {
#   "nombre": "nombre",
#   "latmin": 42.602527,
#   "lonmin": -5.588227,
#   "latmax": 42.603653,
#   "lonmax": -5.583783,
#   "descripcion": ""
# }


app = FastAPI(title="Flota UME León")


app.add_middleware(
   CORSMiddleware,
   allow_origins=["http://localhost:8000", "*"],  # "*" para pruebas
   allow_credentials=True,
   allow_methods=["*"],
   allow_headers=["*"],
)


app.mount("/static", StaticFiles(directory="static"), name="static")


class Incidente(BaseModel):
   lat: float
   lon: float
   prioridad_paciente: str = "NORMAL"




@app.get("/")
async def root():
   return {"flota": len(flota_ambulancias), "status": "online"}


@app.get("/ambulancias")
async def listar_flota():
   return list(flota_ambulancias.values())


@app.post("/ambulancias/crear")
async def crear(zona: str = Body(...)):
   amb = crear_ambulancia(zona)
   return amb.dict()


@app.post("/dispatch")
async def dispatch(incidente: Incidente):
   disponibles = [a for a in flota_ambulancias.values()
                 if a.estado == "AVAILABLE" and a.combustible > 25]
   if not disponibles:
       return {"error": "Sin ambulancias disponibles"}

   # Obtener restricciones una sola vez para estimar tiempos reales de llegada
   areas_bloqueadas = obtenerareasparaors()

   # Selección de la mejor ambulancia por menor tiempo estimado de llegada (no por cercanía lineal)
   mejor = None
   mejor_tiempo = float("inf")

   for amb in disponibles:
       exito_tiempo, info = obtener_ruta_ors(
           amb,
           incidente.lat,
           incidente.lon,
           solo_tiempo=True,
           areasbloqueadas=areas_bloqueadas
       )

       if exito_tiempo and info:
           tiempo_estimado = info.get("duration", float("inf"))
       else:
           # Fallback si ORS no devuelve tiempo para una unidad concreta
           tiempo_estimado = (abs(amb.lat - incidente.lat) + abs(amb.lon - incidente.lon)) * 10000

       if tiempo_estimado < mejor_tiempo:
           mejor_tiempo = tiempo_estimado
           mejor = amb

   if mejor is None:
       return {"error": "No se pudo estimar ruta para ambulancias disponibles"}
  
   # Liberar plaza del hospital si la ambulancia estaba allí
   for nombre, datos in ZONAS_LEON.items():
       if isclose(mejor.lat, datos["lat"], abs_tol=0.001) and \
          isclose(mejor.lon, datos["lon"], abs_tol=0.001):
           datos["ambulancias_actuales"] = max(0, datos["ambulancias_actuales"] - 1)
           break

   # 1. Asignar datos básicos
   mejor.estado = "EN_ROUTE_PATIENT"
   mejor.prioridad_paciente = incidente.prioridad_paciente
   mejor.dest_lat = incidente.lat
   mejor.dest_lon = incidente.lon

   # 3. Llamar a ORS pasando las áreas a evitar
   exito_ruta = obtener_ruta_ors(mejor, incidente.lat, incidente.lon, areasbloqueadas=areas_bloqueadas)
  
   return {"ambulancia": mejor.id, "estado": mejor.estado, "ruta_real": exito_ruta}


@app.websocket("/ws/flota")
async def ws_flota(websocket: WebSocket):
   await websocket.accept()
   try:
       while True:
           # Serializable
           await websocket.send_json([a.dict() for a in flota_ambulancias.values()])
           await asyncio.sleep(1)
   except WebSocketDisconnect:
       pass


@app.get("/hospitales")
async def listar_hospitales():
   hospitales_info = {}
  
   # Obtenemos la lista de ambulancias una sola vez para eficiencia
   todas_las_ambulancias = list(flota_ambulancias.values())


   for nombre, datos in ZONAS_LEON.items():
       p_normal = int(datos.get("pacientes", 0))
       p_uci = int(datos.get("pacientes_uci", 0))
       total_pacientes = p_normal + p_uci
       capacidad_p = datos.get("capacidad_pacientes", 1)
       ocupacion_pct = round((total_pacientes / capacidad_p) * 100, 1)


       hospitales_info[nombre] = {
           "coordenadas": {"lat": datos["lat"], "lon": datos["lon"]},
           "capacidad_ambulancias": datos.get("capacidad_ambulancias", 0),
           "ambulancias_actuales": datos.get("ambulancias_actuales", 0),
           "pacientes": p_normal,
           "pacientes_uci": p_uci,
           "estado": "🟢 LIBRE" if ocupacion_pct < 80 else "🟡 OCUPADO" if ocupacion_pct < 95 else "🔴 SATURADO"
       }
  
   return {
       "total_hospitales": len(hospitales_info),
       "hospitales": hospitales_info
   }

# ENDPOINTS DE RESTRICCIONES
@app.post("/restricciones/crear")
async def apicrearrestriccion(restriccion: Restriccion):
    return crearrestriccion(restriccion)

@app.get("/restricciones")
async def apilistarrestricciones():
    return listarrestricciones()

@app.delete("/restricciones/{nombre}")
async def apieliminarrestriccion(nombre: str):
    return eliminarrestriccion(nombre)


@app.on_event("startup")
async def startup():
   crear_ambulancia("Hospital Universitario de León")
   crear_ambulancia("Hospital San Juan de Dios")


   asyncio.create_task(simular_telemetria())


if __name__ == "__main__":
   uvicorn.run(app, host="0.0.0.0", port=8000)
