import math
from math import isclose
from pydantic import BaseModel
from typing import Dict, Optional, List
import random
import asyncio
import time
from orsService import obtener_ruta_ors
from restriccion import obtenerareasparaors


class EstadoAmbulancia(BaseModel):
   id: str
   lat: float
   lon: float
   velocidad: float
   combustible: float
   pacientes: int
   estado: str
   prioridad_paciente: Optional[str] = None
   dest_lat: float = 0.0
   dest_lon: float = 0.0
   orig_lat: float = 0.0
   orig_lon: float = 0.0
   tiempo_espera_fin: float = 0.0


   ruta_puntos: List = []
   indice_ruta: int = 0


flota_ambulancias: Dict[str, EstadoAmbulancia] = {}
contador_id = 1


ZONAS_LEON = {
   "Hospital Universitario de León": {
       "lat": 42.6192, "lon": -5.5742,
       "capacidad_ambulancias": 4,
       "capacidad_pacientes": 200,
       "capacidad_uci": 28,
       "ambulancias_actuales": 0,
       "pacientes": 0,
       "pacientes_uci": 0
   },
   "Hospital San Juan de Dios": {
       "lat": 42.6076, "lon": -5.5946,
       "capacidad_ambulancias": 4,
       "capacidad_pacientes": 200,
       "capacidad_uci": 28,
       "ambulancias_actuales": 0,
       "pacientes": 0,
       "pacientes_uci": 0
   },
   "Hospital HM Regla": {
       "lat": 42.6006, "lon": -5.5671,
       "capacidad_ambulancias": 4,
       "capacidad_pacientes": 200,
       "capacidad_uci": 28,
       "ambulancias_actuales": 0,
       "pacientes": 0,
       "pacientes_uci": 0
   },
   "Hospital Monte San Isidro": {
       "lat": 42.6389, "lon": -5.5946,
       "capacidad_ambulancias": 4,
       "capacidad_pacientes": 200,
       "capacidad_uci": 28,
       "ambulancias_actuales": 0,
       "pacientes": 0,
       "pacientes_uci": 0
   }
}


def crear_ambulancia(zona: str):
   global contador_id
   id_unico = f"UME-{contador_id:03d}"
   contador_id += 1


   zona_data = ZONAS_LEON.get(zona, ZONAS_LEON["Hospital Universitario de León"]) # Por defecto el Hospital Universitario de León
   # Incremento de ambulancias en el hospital
   zona_data["ambulancias_actuales"] = zona_data.get("ambulancias_actuales", 0) + 1


   nueva_ambulancia = EstadoAmbulancia(
       id = id_unico,
       lat = zona_data["lat"],
       lon = zona_data["lon"],
       velocidad = 0,
       combustible = 85.5,
       pacientes = 0,
       estado = "AVAILABLE",
       prioridad_paciente = None,
       orig_lat = zona_data["lat"],
       orig_lon = zona_data["lon"],
       tiempo_espera_fin = 0.0,


       ruta_puntos = [],
       indice_ruta = 0
   )


   flota_ambulancias[id_unico] = nueva_ambulancia
   return nueva_ambulancia


async def simular_telemetria():
   while True:
       try:
           for amb in flota_ambulancias.values():
               # 1. Consumo de combustible (igual que antes)
               if amb.velocidad > 0:
                   amb.combustible -= (0.02 + (amb.velocidad / 100) * 0.08)
               amb.combustible = max(0, min(100, amb.combustible))


               # 2. GESTIÓN DE MOVIMIENTO
               if amb.estado in ["EN_ROUTE_PATIENT", "EN_ROUTE_HOSPITAL"]:
                  
                   # --- PROTECCIÓN ANTI-CONGELACIÓN ---
                   # Si está en ruta pero NO TIENE PUNTOS (error de API), creamos ruta lineal aquí mismo
                   if not amb.ruta_puntos:
                       print(f"⚠️ {amb.id} en ruta sin puntos. Generando trayectoria de emergencia...")
                       pasos = 30
                       amb.ruta_puntos = [
                           [
                               amb.lon + (amb.dest_lon - amb.lon) * (i / pasos),
                               amb.lat + (amb.dest_lat - amb.lat) * (i / pasos)
                           ] for i in range(pasos + 1)
                       ]
                       amb.indice_ruta = 0


                   # --- MOVIMIENTO PASO A PASO ---
                   if amb.indice_ruta < len(amb.ruta_puntos):
                       punto = amb.ruta_puntos[amb.indice_ruta]
                       amb.lon = punto[0]
                       amb.lat = punto[1]
                       amb.indice_ruta += 1
                       amb.velocidad = random.uniform(70, 90)
                   else:
                       # LLEGADA
                       amb.velocidad = 0
                       if amb.estado == "EN_ROUTE_PATIENT":
                           if random.random() < 0.15:
                               print(f"🚑 {amb.id}: Paciente tratado in situ. Disponible.")
                               resultado_h = hospital_mas_rapido(amb)
                               if resultado_h:
                                   h_nombre, h_lat, h_lon, _, _ = resultado_h
                                   restricciones = obtenerareasparaors()
                                   
                                   # Print de esquivado
                                   msg_corte = f"evitando {len(restricciones)} zonas de obras/cortes" if restricciones else "ruta despejada"
                                   print(f"🛡️ {amb.id}: Calculando ruta de retorno a {h_nombre} ({msg_corte}).")
                                   
                                   obtener_ruta_ors(amb, h_lat, h_lon, areasbloqueadas=restricciones)
                                   amb.estado = "EN_ROUTE_HOSPITAL"
                                   amb.pacientes = 0  # Importante: vuelve vacío
                               else:
                                   # Si no hay hospitales (raro), se queda disponible donde está
                                   amb.estado = "AVAILABLE"
                                   amb.pacientes = 0
                           else:
                               # --- CASO RECOGIDA Y TRASLADO ---
                               amb.estado = "ARRIVED_PATIENT"
                               amb.pacientes = random.randint(1, 2)
                               print(f"🚨 {amb.id}: Recogidos {amb.pacientes} paciente(s).")
                          
                      
                       elif amb.estado == "EN_ROUTE_HOSPITAL":
                            # BUSCAR EL HOSPITAL MÁS CERCANO PARA ENTREGAR AL PACIENTE
                            entregado = False


                            for nombre, datos in ZONAS_LEON.items():
                               # Si está a menos de 10 metros del hospital
                               if isclose(amb.lat, datos["lat"], abs_tol=0.002) and \
                               isclose(amb.lon, datos["lon"], abs_tol=0.002):
                                    if amb.pacientes > 0:
                                        # Caso: Traslado de pacientes real
                                        pacientes_entreg = int(amb.pacientes)
                                        if amb.prioridad_paciente in ["ALTA", "CRITICA"]:
                                            datos["pacientes_uci"] += pacientes_entreg
                                        else:
                                            datos["pacientes"] += pacientes_entreg
                                        print(f"✅ {amb.id} entregó {pacientes_entreg} paciente(s) en {nombre}. UCI: {datos['pacientes_uci']}")
                                    else:
                                        # Caso: Retorno tras tratamiento in situ
                                        print(f"🏠 {amb.id} regresó a base en {nombre} (Disponible).")

                                    amb.lat, amb.lon = datos["lat"], datos["lon"]
                                    entregado = True
                                    break
                            
                            if entregado:
                                amb.estado = "AVAILABLE"
                                amb.pacientes = 0
                                amb.prioridad_paciente = None
                                amb.ruta_puntos = []
                                amb.indice_ruta = 0
                            else:
                                if not amb.ruta_puntos or amb.indice_ruta >= len(amb.ruta_puntos):
                                    amb.lat, amb.lon = amb.dest_lat, amb.dest_lon
                                    print(f"📍 {amb.id}: Ajuste final de posición al hospital.")


               elif amb.estado == "ARRIVED_PATIENT":
                   resultado_hospital = hospital_mas_rapido(amb)

                   if resultado_hospital:
                       hospital_nombre, h_lat, h_lon, datos_h, tiempo_min = resultado_hospital
                       print(f"🚑 {amb.id}: → {hospital_nombre} ({tiempo_min:.0f}min)")

                       restricciones = obtenerareasparaors()

                       if restricciones:
                           print(f"🚧 {amb.id}: ¡ATENCIÓN! Esquivando calles cortadas en ruta hacia {hospital_nombre}.")
                       else:
                           print(f"🚑 {amb.id}: Ruta despejada hacia {hospital_nombre}.")

                       exito = obtener_ruta_ors(amb, h_lat, h_lon, areasbloqueadas=restricciones)
                       if exito:
                           amb.estado = "EN_ROUTE_HOSPITAL"
                       else:
                           # Fallback ruta lineal si falla ORS
                           pasos = 30
                           amb.ruta_puntos = [[amb.lon + (h_lon - amb.lon) * (i/pasos),
                                           amb.lat + (h_lat - amb.lat) * (i/pasos)]
                                           for i in range(pasos + 1)]
                           amb.indice_ruta = 0
                           amb.estado = "EN_ROUTE_HOSPITAL"
                   else:
                       # 🚨 SI NO HAY HOSPITALES CON ESPACIO
                       print(f"⚠️ {amb.id}: No hay hospitales con espacio. Reintentando en 5s...")
                       # Se queda en ARRIVED_PATIENT para reintentar en la siguiente iteración
       except Exception as e:
           print(f"❌ Error crítico en telemetría: {e}")


       await asyncio.sleep(1)


def hospital_mas_rapido(amb):
   mejor_tiempo = float('inf')
   mejor_hospital_data = None
  
   print(f"⏱️ {amb.id}: Buscando hospital con plazas libres...")
  
   # 1. Filtrar hospitales con espacio (UNA SOLA VEZ)
   # He añadido una protección: si tienes nombres duplicados en ZONAS_LEON, esto los limpia
   hospitales_candidatos = []
   vistos = set()
   for nombre, datos in ZONAS_LEON.items():
       # Evitamos procesar el mismo hospital si tienes "Urgencias" y "Hospital" duplicados
       coords = (datos["lat"], datos["lon"])
       if coords in vistos:
           continue
          
       if datos["ambulancias_actuales"] < datos["capacidad_ambulancias"]:
           hospitales_candidatos.append((nombre, datos))
           vistos.add(coords)
       else:
           print(f"  🚫 {nombre} está lleno ({datos['ambulancias_actuales']}/{datos['capacidad_ambulancias']})")


   # 2. Si no hay ningún hospital libre
   if not hospitales_candidatos:
       print(f"🚨 ¡ALERTA! Sistema colapsado. {amb.id} esperando plaza libre...")
       return None
   
   restricciones_actuales = obtenerareasparaors()
  
   # 3. Consultar tiempos para los candidatos
   for nombre, datos in hospitales_candidatos:
       exito, info = obtener_ruta_ors(amb, datos["lat"], datos["lon"], solo_tiempo=True, areasbloqueadas=restricciones_actuales)
      
       if exito:
           tiempo_min = info['duration'] / 60
           distancia_km = info['distance'] / 1000
           print(f"  🏥 {nombre}: {tiempo_min:.1f} min reales ({distancia_km:.1f} km)")
       else:
           # Fallback matemático si falla la API
           dist_km = math.sqrt(((datos["lon"]-amb.lon)*82)**2 + ((datos["lat"]-amb.lat)*111)**2)
           tiempo_min = (dist_km / 60) * 60 # Estimación a 60km/h
           print(f"  ⚠️ {nombre}: {tiempo_min:.1f} min est. (Error API)")


       if tiempo_min < mejor_tiempo:
           mejor_tiempo = tiempo_min
           mejor_hospital_data = (nombre, datos["lat"], datos["lon"], datos, tiempo_min)


   # 4. Confirmar reserva
   if mejor_hospital_data:
       nombre_h = mejor_hospital_data[0]
       # Usamos el nombre original del diccionario para actualizar el contador
       ZONAS_LEON[nombre_h]["ambulancias_actuales"] += 1
       print(f"🔒 Plaza reservada en {nombre_h} para {amb.id}. (Ocupación: {ZONAS_LEON[nombre_h]['ambulancias_actuales']}/{ZONAS_LEON[nombre_h]['capacidad_ambulancias']})")
  
   return mejor_hospital_data