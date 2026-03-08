# Flota-UME-Leon
Este proyecto es un sistema de monitorización y despacho de ambulancias en tiempo real para la ciudad de León. La aplicación resuelve un problema crítico en emergencias: "el camino mas corto no siempre es el más rápido".

El sistema utiliza datos cartográficos reales para evitar atascos, obras o eventos que bloqueen la circulación, optimizando el tiempo de respuesta.

# Equipo del proyecto
- Marc Medina Ruiz
- Sáhira Cañón Alcalde
- David Llamazares Calvo
- Hugo Vega Alonso
  
# Funcionalidad Clave
- Cálculo de Rutas Dinámicas: Integración con la API de OpenRouteService para obtener trayectorias óptimas basadas en el estado actual de la infraestructura.
- Evasión de Obstáculos: Capacidad para definir y esquivar áreas bloqueadas (obras, accidentes o tráfico denso) configuradas desde una centralita.
- Telemetría en Tiempo Real: Simulación del movimiento de las unidades, consumo de combustible y estado operativo (disponible, en ruta, con paciente).
- Asignación Hospitalaria Inteligente: Identificación del hospital más cercano con plazas disponibles y reserva automática de plaza para el ingreso.

# Tecnologías Utilizadas
- Backend: Python con FastAPI para la gestión de datos y lógica de negocio.
- Frontend: Leaflet.js para la visualización cartográfica e interacción con el mapa.
- Servicios de Mapas: OpenRouteService (ORS) para el motor de enrutamiento dinámico.

# Configuración del Proyecto
1. Clonar el repositorio.
2. Instalar dependencias: pip install -r requirements.txt.
3. Variables de Entorno: Crear un archivo .env y añadir tu ORS_API_KEY.
4. Lanzar el servidor: uvicorn main:app --reload --host 0.0.0.0 --port 8000
5. Acceder a la interfaz: http://localhost:8000/static/index.html
