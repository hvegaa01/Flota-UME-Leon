const map = L.map("map").setView([42.60, -5.58], 12);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '© OpenStreetMap contributors'
}).addTo(map);

// Capas para ambulancias y rutas
const ambulanciasLayer = L.layerGroup().addTo(map);
const rutasLayer = L.layerGroup().addTo(map);
const restriccionesLayer = L.layerGroup().addTo(map);
const dibujoTemporalLayer = L.layerGroup().addTo(map);
const pacientesLayer = L.layerGroup().addTo(map);

const colores = {
    AVAILABLE: "#00ff00",
    EN_ROUTE_PATIENT: "#FFFF00", 
    EN_ROUTE_HOSPITAL: "#FFA500",
    ARRIVED_PATIENT:     "#FF69B4",
    CRITICAL: "#FF0000",
    RESUPPLY: "#800080", 
    REFUEL: "#FFA500", 
    REPAIR: "#808080", 
    TRAFFIC: "#FF69B4"
};

// Variables para controlar rutas
let rutaActual = null;
let modoAgregarRestriccion = false;
let modoAgregarPaciente = false;
let puntosRestriccionTemporal = [];
let lineaTemporal = null;
let poligonoTemporal = null;
const pacientesPendientes = {};

const statusEl = document.getElementById("status");
const actionLogEl = document.getElementById("action-log");
const fleetTotalEl = document.getElementById("fleet-total");
const fleetSummaryEl = document.getElementById("fleet-summary");
const fleetListEl = document.getElementById("fleet-list");
const hospitalTotalEl = document.getElementById("hospital-total");
const hospitalSummaryEl = document.getElementById("hospital-summary");
const hospitalListEl = document.getElementById("hospital-list");
const selectPrioridadPaciente = document.getElementById("select-prioridad-paciente");
const selectHospitalOrigen = document.getElementById("select-hospital-origen");
const btnCrearAmbulancia = document.getElementById("btn-crear-ambulancia");
const btnAgregarPaciente = document.getElementById("btn-agregar-paciente");
const btnAgregarRestriccion = document.getElementById("btn-agregar-restriccion");
const btnFinalizarRestriccion = document.getElementById("btn-finalizar-restriccion");
const btnCancelarRestriccion = document.getElementById("btn-cancelar-restriccion");

function setBotonActivo(boton, activo) {
    if (!boton) return;
    boton.classList.toggle("active", activo);
}

const actualizarStatus = (texto) => {
    if (statusEl) {
        statusEl.textContent = texto;
    }
};

const mostrarAccion = (texto) => {
    if (!actionLogEl) return;
    actionLogEl.textContent = texto;
};

const formatearEstado = (estado = "") => estado.replaceAll("_", " ").toUpperCase();

function renderPanelFlota(flota = []) {
    if (fleetTotalEl) {
        fleetTotalEl.textContent = `${flota.length} unidades`;
    }

    if (fleetSummaryEl) {
        const conteoEstados = flota.reduce((acc, amb) => {
            acc[amb.estado] = (acc[amb.estado] || 0) + 1;
            return acc;
        }, {});

        fleetSummaryEl.innerHTML = "";
        Object.entries(conteoEstados).forEach(([estado, total]) => {
            const item = document.createElement("div");
            item.className = "fleet-summary-item";
            item.innerHTML = `<span>${formatearEstado(estado)}</span><strong>${total}</strong>`;
            fleetSummaryEl.appendChild(item);
        });
    }

    if (fleetListEl) {
        fleetListEl.innerHTML = "";
        flota.forEach((amb) => {
            const colorEstado = colores[amb.estado] || "#94a3b8";
            const card = document.createElement("div");
            card.className = "fleet-item";
            card.innerHTML = `
                <div class="fleet-row">
                    <div class="fleet-id">🚑 ${amb.id}</div>
                    <span class="estado-tag" style="background:${colorEstado}">${formatearEstado(amb.estado)}</span>
                </div>
                <div class="fleet-meta">
                    <span>⛽ ${amb.combustible.toFixed(0)}%</span>
                    <span>⚡ ${amb.velocidad.toFixed(0)} km/h</span>
                </div>
            `;
            fleetListEl.appendChild(card);
        });
    }
}

function agregarMarcadorPaciente(ambulanciaId, lat, lon, prioridad) {
    if (!ambulanciaId) return;

    if (pacientesPendientes[ambulanciaId]) {
        pacientesLayer.removeLayer(pacientesPendientes[ambulanciaId].marker);
    }

    const marker = L.circleMarker([lat, lon], {
        radius: 9,
        fillColor: "#ef4444",
        color: "#ffffff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.9
    })
        .bindPopup(`🧑 Paciente pendiente<br>Prioridad: ${prioridad}`)
        .addTo(pacientesLayer);

    pacientesPendientes[ambulanciaId] = { marker, lat, lon, prioridad };
}

function limpiarPacientesRecogidos(flota = []) {
    const estadoPorAmbulancia = new Map(flota.map((amb) => [amb.id, amb.estado]));

    Object.keys(pacientesPendientes).forEach((ambulanciaId) => {
        const estado = estadoPorAmbulancia.get(ambulanciaId);

        if (!estado || estado !== "EN_ROUTE_PATIENT") {
            pacientesLayer.removeLayer(pacientesPendientes[ambulanciaId].marker);
            delete pacientesPendientes[ambulanciaId];
        }
    });
}

function renderPanelHospitales(payload = {}) {
    const hospitales = payload.hospitales || {};
    const entradas = Object.entries(hospitales);

    if (hospitalTotalEl) {
        hospitalTotalEl.textContent = `${entradas.length} centros`;
    }

    if (hospitalSummaryEl) {
        const resumen = { libre: 0, ocupado: 0, saturado: 0 };
        entradas.forEach(([, info]) => {
            const estado = (info.estado || "").toUpperCase();
            if (estado.includes("SATURADO")) resumen.saturado += 1;
            else if (estado.includes("OCUPADO")) resumen.ocupado += 1;
            else resumen.libre += 1;
        });

        hospitalSummaryEl.innerHTML = "";
        [
            ["🟢 LIBRE", resumen.libre],
            ["🟡 OCUPADO", resumen.ocupado],
            ["🔴 SATURADO", resumen.saturado],
        ].forEach(([label, total]) => {
            const item = document.createElement("div");
            item.className = "fleet-summary-item";
            item.innerHTML = `<span>${label}</span><strong>${total}</strong>`;
            hospitalSummaryEl.appendChild(item);
        });
    }

    if (hospitalListEl) {
        hospitalListEl.innerHTML = "";
        entradas.forEach(([nombre, info]) => {
            const card = document.createElement("div");
            card.className = "hospital-item";
            card.innerHTML = `
                <div class="fleet-row">
                    <div class="hospital-name">🏥 ${nombre}</div>
                    <span class="hospital-state">${info.estado || "SIN DATO"}</span>
                </div>
                <div class="hospital-meta">
                    <span>🚑 ${info.ambulancias_actuales}/${info.capacidad_ambulancias}</span>
                    <span>🧑 ${info.pacientes}</span>
                    <span>🫀 UCI ${info.pacientes_uci}</span>
                </div>
            `;
            hospitalListEl.appendChild(card);
        });
    }
}

function dibujarRestricciones(areas = []) {
    restriccionesLayer.clearLayers();

    areas.forEach((area) => {
        if (Array.isArray(area.puntos) && area.puntos.length >= 3) {
            const latlngs = area.puntos.map((p) => [p.lat, p.lon]);
            L.polygon(latlngs, {
                color: "#ff3b30",
                weight: 2,
                fillColor: "#ff3b30",
                fillOpacity: 0.2
            })
                .bindPopup(`🚫 ${area.nombre}<br>${area.descripcion || "Sin descripción"}`)
                .addTo(restriccionesLayer);
            return;
        }

        const bounds = [
            [area.latmin, area.lonmin],
            [area.latmax, area.lonmax]
        ];

        L.rectangle(bounds, {
            color: "#ff3b30",
            weight: 2,
            fillColor: "#ff3b30",
            fillOpacity: 0.2
        })
            .bindPopup(`🚫 ${area.nombre}<br>${area.descripcion || "Sin descripción"}`)
            .addTo(restriccionesLayer);
    });
}

function limpiarDibujoTemporal() {
    dibujoTemporalLayer.clearLayers();
    lineaTemporal = null;
    poligonoTemporal = null;
}

function renderDibujoTemporal() {
    limpiarDibujoTemporal();

    puntosRestriccionTemporal.forEach((punto) => {
        L.circleMarker([punto.lat, punto.lon], {
            radius: 6,
            fillColor: "#ffd60a",
            color: "#ffffff",
            weight: 2,
            fillOpacity: 1
        }).addTo(dibujoTemporalLayer);
    });

    if (puntosRestriccionTemporal.length >= 2) {
        lineaTemporal = L.polyline(
            puntosRestriccionTemporal.map((p) => [p.lat, p.lon]),
            { color: "#ffd60a", weight: 3, dashArray: "6, 6" }
        ).addTo(dibujoTemporalLayer);
    }

    if (puntosRestriccionTemporal.length >= 3) {
        poligonoTemporal = L.polygon(
            puntosRestriccionTemporal.map((p) => [p.lat, p.lon]),
            { color: "#ffd60a", weight: 2, fillColor: "#ffd60a", fillOpacity: 0.15 }
        ).addTo(dibujoTemporalLayer);
    }
}

function activarModoRestriccion() {
    desactivarModoPaciente();
    modoAgregarRestriccion = true;
    puntosRestriccionTemporal = [];
    limpiarDibujoTemporal();

    if (btnAgregarRestriccion) btnAgregarRestriccion.textContent = "Dibujo activo";
    setBotonActivo(btnAgregarRestriccion, true);
    if (btnFinalizarRestriccion) btnFinalizarRestriccion.style.display = "block";
    if (btnCancelarRestriccion) btnCancelarRestriccion.style.display = "block";

    actualizarStatus("Modo zona activo: añade puntos y pulsa Finalizar zona");
}

function desactivarModoRestriccion(status = "Conectado | Elige una opción") {
    modoAgregarRestriccion = false;
    puntosRestriccionTemporal = [];
    limpiarDibujoTemporal();

    if (btnAgregarRestriccion) btnAgregarRestriccion.textContent = "Dibujar zona bloqueada";
    setBotonActivo(btnAgregarRestriccion, false);
    if (btnFinalizarRestriccion) btnFinalizarRestriccion.style.display = "none";
    if (btnCancelarRestriccion) btnCancelarRestriccion.style.display = "none";

    actualizarStatus(status);
}

function activarModoPaciente() {
    if (modoAgregarRestriccion) {
        desactivarModoRestriccion("Modo paciente activo");
    }

    modoAgregarPaciente = true;
    if (btnAgregarPaciente) btnAgregarPaciente.textContent = "Paciente: activo";
    setBotonActivo(btnAgregarPaciente, true);
    actualizarStatus("Modo paciente activo: haz clic en el mapa para crear incidente");
}

function desactivarModoPaciente(status = "Conectado | Elige una opción") {
    modoAgregarPaciente = false;
    if (btnAgregarPaciente) btnAgregarPaciente.textContent = "Añadir paciente";
    setBotonActivo(btnAgregarPaciente, false);
    actualizarStatus(status);
}

async function finalizarRestriccion() {
    if (puntosRestriccionTemporal.length < 3) {
        alert("Necesitas al menos 3 puntos para cerrar la zona.");
        return;
    }

    const nombre = prompt("Nombre de la zona bloqueada:");
    if (!nombre) {
        actualizarStatus("Falta nombre: sigue dibujando o cancela");
        return;
    }

    const descripcion = prompt("Descripción (opcional):") || "";

    const latitudes = puntosRestriccionTemporal.map((p) => p.lat);
    const longitudes = puntosRestriccionTemporal.map((p) => p.lon);

    const payload = {
        nombre,
        descripcion,
        latmin: Math.min(...latitudes),
        lonmin: Math.min(...longitudes),
        latmax: Math.max(...latitudes),
        lonmax: Math.max(...longitudes),
        puntos: puntosRestriccionTemporal
    };

    try {
        const res = await fetch("/restricciones/crear", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.detail || "No se pudo crear la restricción");
        }

        await cargarRestricciones();
        alert(`✅ Zona bloqueada creada: ${data.restriccion.nombre}`);
        desactivarModoRestriccion();
    } catch (error) {
        alert(`❌ Error al crear zona: ${error.message}`);
    }
}

async function cargarRestricciones() {
    try {
        const res = await fetch("/restricciones");
        if (!res.ok) throw new Error("No se pudieron cargar restricciones");

        const data = await res.json();
        dibujarRestricciones(data.areas || []);
    } catch (error) {
        console.error("Error cargando restricciones:", error);
    }
}

async function cargarHospitales() {
    if (!selectHospitalOrigen) return;

    try {
        const res = await fetch("/hospitales");
        if (!res.ok) throw new Error("No se pudo cargar hospitales");

        const data = await res.json();
        const hospitales = data.hospitales || {};

        selectHospitalOrigen.innerHTML = "";
        Object.keys(hospitales).forEach((nombre) => {
            const option = document.createElement("option");
            option.value = nombre;
            option.textContent = nombre;
            selectHospitalOrigen.appendChild(option);
        });

        if (!selectHospitalOrigen.value && selectHospitalOrigen.options.length > 0) {
            selectHospitalOrigen.selectedIndex = 0;
        }
    } catch (error) {
        selectHospitalOrigen.innerHTML = '<option value="">Sin hospitales</option>';
        mostrarAccion("❌ No se pudieron cargar hospitales");
    }
}

async function cargarEstadoHospitales() {
    try {
        const res = await fetch("/hospitales");
        if (!res.ok) throw new Error("No se pudo cargar estado de hospitales");
        const data = await res.json();
        renderPanelHospitales(data);
    } catch (error) {
        if (hospitalListEl) {
            hospitalListEl.innerHTML = '<div class="hospital-item">❌ Error cargando hospitales</div>';
        }
    }
}

async function crearAmbulanciaDesdePanel() {
    if (!selectHospitalOrigen || !selectHospitalOrigen.value) {
        mostrarAccion("⚠️ Selecciona un hospital primero");
        return;
    }

    const zona = selectHospitalOrigen.value;

    try {
        const res = await fetch("/ambulancias/crear", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(zona)
        });

        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.detail || "No se pudo crear ambulancia");
        }

        mostrarAccion(`✅ Ambulancia ${data.id} añadida en ${zona}`);
        actualizarStatus("Ambulancia creada correctamente");
        await cargarHospitales();
        await cargarEstadoHospitales();
    } catch (error) {
        mostrarAccion(`❌ Error al crear ambulancia: ${error.message}`);
    }
}

if (btnAgregarRestriccion) {
    btnAgregarRestriccion.addEventListener("click", () => {
        if (modoAgregarRestriccion) {
            desactivarModoRestriccion("Creación cancelada");
            return;
        }
        activarModoRestriccion();
    });
}

if (btnAgregarPaciente) {
    btnAgregarPaciente.addEventListener("click", () => {
        if (modoAgregarPaciente) {
            desactivarModoPaciente();
            return;
        }
        activarModoPaciente();
    });
}

if (btnFinalizarRestriccion) {
    btnFinalizarRestriccion.addEventListener("click", finalizarRestriccion);
}

if (btnCancelarRestriccion) {
    btnCancelarRestriccion.addEventListener("click", () => {
        desactivarModoRestriccion("Creación cancelada");
    });
}

if (btnCrearAmbulancia) {
    btnCrearAmbulancia.addEventListener("click", crearAmbulanciaDesdePanel);
}

const ws = new WebSocket("ws://localhost:8000/ws/flota");
ws.onmessage = (event) => {
    console.log("Datos:", event.data);
    const flota = JSON.parse(event.data);
    limpiarPacientesRecogidos(flota);
    renderPanelFlota(flota);
    ambulanciasLayer.clearLayers();
    
    flota.forEach(amb => {
        const color = colores[amb.estado] || "#000";
    
        L.circleMarker([amb.lat, amb.lon], {
            radius: 12,
            fillColor: color,
            color: "white",
            weight: 3,
            opacity: 1,
            fillOpacity: 0.85
        }).bindPopup(`
            🚑 ${amb.id}<br>
            📍 ${amb.lat.toFixed(4)}, ${amb.lon.toFixed(4)}<br>
            ${amb.estado.replace('_', ' ').toUpperCase()}<br>
            ⚡ ${amb.velocidad.toFixed(0)}km/h | ⛽ ${amb.combustible.toFixed(0)}%
        `).addTo(ambulanciasLayer);
    });

    localStorage.setItem("ultimaFlota", JSON.stringify(flota));
};

ws.onopen = () => {
    console.log("WebSocket OK");
    actualizarStatus("Conectado: elige una acción para empezar");
};

ws.onclose = () => {
    actualizarStatus("Desconectado");
};

// CLICK MAPA con RUTA REAL
map.on("click", async (e) => {
    if (modoAgregarRestriccion) {
        puntosRestriccionTemporal.push({ lat: e.latlng.lat, lon: e.latlng.lng });
        renderDibujoTemporal();
        actualizarStatus(`Modo zona: ${puntosRestriccionTemporal.length} punto(s) añadidos`);

        return;
    }

    if (!modoAgregarPaciente) {
        actualizarStatus("Pulsa 'Añadir paciente' para crear un incidente");
        return;
    }

    const incidente = { 
        lat: e.latlng.lat, 
        lon: e.latlng.lng, 
        prioridad_paciente: selectPrioridadPaciente?.value || "ALTA"
    };
    
    console.log("📍 Incidente:", incidente);
    
    // Dispatch ambulancia
    const res = await fetch("/dispatch", {
        method: "POST", 
        headers: {"Content-Type": "application/json"}, 
        body: JSON.stringify(incidente)
    });
    const data = await res.json();
    
    if (data.error) {
        alert(data.error);
        actualizarStatus("No se pudo asignar ambulancia");
        mostrarAccion("❌ No hay ambulancias disponibles para ese incidente");
        await cargarEstadoHospitales();
        return;
    }

    desactivarModoPaciente("Conectado | Elige una opción");
    
    // Ambulancia asignada
    const flota = JSON.parse(localStorage.getItem('ultimaFlota') || '[]');
    const ambAsignada = flota.find(a => a.id === data.ambulancia);
    
    alert(`🚑 ${data.ambulancia} EN CAMINO!\n📍 ${incidente.lat.toFixed(4)}, ${incidente.lon.toFixed(4)}`);
    mostrarAccion(`🚑 ${data.ambulancia} asignada (${incidente.prioridad_paciente})`);
    agregarMarcadorPaciente(data.ambulancia, incidente.lat, incidente.lon, incidente.prioridad_paciente);
    await cargarEstadoHospitales();
    
    // MOSTRAR RUTA REAL OpenRouteService
    if (ORS_KEY && ambAsignada) {
        // Limpia ruta anterior
        if (rutaActual) {
            map.removeControl(rutaActual);
        }
        
        // RUTA EMERGENCIA por CARRETERA REAL
        rutaActual = L.Routing.control({
            waypoints: [
                L.latLng(ambAsignada.lat, ambAsignada.lon),
                L.latLng(incidente.lat, incidente.lon)
            ],
            router: L.Routing.openRouteService(ORS_KEY, {
                serviceUrl: 'https://api.openrouteservice.org/v2',
                profile: 'driving-emergency',  // 🚨 PRIORIDAD AMBULANCIA
                preference: 'fastest'
            }),
            lineOptions: { 
                styles: [{
                    color: '#FF0000', 
                    weight: 8, 
                    opacity: 0.9,
                    dashArray: '10, 5'
                }]
            },
            show: false,        // Sin panel instrucciones
            addWaypoints: false,
            draggableWaypoints: false,
            createMarker: () => null  // Sin marcadores extra
        }).addTo(map);
        
        // Centra ruta
        map.fitBounds(rutaActual.getBounds());
    }
    
});

cargarRestricciones();
cargarHospitales();
cargarEstadoHospitales();
setInterval(cargarEstadoHospitales, 3000);


