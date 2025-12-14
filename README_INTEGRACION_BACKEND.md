# 🚀 Integración Mi Band 5 → Risk Advisor Backend

## 📋 Resumen

Este sistema envía automáticamente la frecuencia cardíaca de la Mi Band 5 al backend `risk-advisor-backend` cada vez que se lee un nuevo valor.

## 🏗️ Arquitectura

```
Mi Band 5 (Gadgetbridge)
    ↓ Bluetooth
Teléfono Android (servidor Flask)
    ↓ HTTP POST
Backend FastAPI (risk-advisor-backend)
    ↓
Base de datos PostgreSQL
```

## 📦 Componentes Creados

### 1. Backend - Endpoint `/miband/frecuencia`

**Archivo:** `/home/napo/risk-advisor-backend/app/routes/miband.py`

**Funcionalidad:**
- Recibe frecuencia cardíaca en formato JSON
- Valida que el viaje esté activo
- Crea nueva lectura en `lecturas_sensores`
- Retorna confirmación con timestamp

**Request:**
```json
{
  "id_viaje": 123,
  "frecuencia_cardiaca": 78
}
```

**Response:**
```json
{
  "id_lectura": 456,
  "id_viaje": 123,
  "frecuencia_cardiaca": 78,
  "timestamp": "2025-12-14T10:30:45",
  "mensaje": "Frecuencia cardíaca 78 BPM registrada exitosamente"
}
```

### 2. Servidor Mi Band - Envío Automático

**Archivo:** `/home/napo/server_mi_band/servidor_gadgetbridge_oficial.py`

**Nuevas funcionalidades:**
- Función `enviar_hr_a_backend()` - Envía POST al backend
- Integración en `leer_sqlite()` - Envía HR cuando se lee de SQLite
- Integración en `capturar_broadcasts()` - Envía HR cuando se captura de logcat
- Estadísticas de envíos (exitosos/fallidos)

## 🛠️ Configuración

### 1. Instalar dependencia en el servidor Mi Band

```bash
# En Termux
pip install requests
```

### 2. Configurar URL del backend

```bash
# Opción A: Desde navegador
http://<IP_TELEFONO>:5000/backend/url/192.168.1.100:8000

# Opción B: Modificar servidor_gadgetbridge_oficial.py
BACKEND_CONFIG = {
    "url": "http://192.168.1.100:8000",  # ← Cambiar por tu IP
    ...
}
```

### 3. Configurar ID de viaje activo

```bash
http://<IP_TELEFONO>:5000/backend/viaje/123
```

### 4. Activar envío automático

```bash
http://<IP_TELEFONO>:5000/backend/activar
```

## 🚀 Uso Completo

### Paso a Paso

1. **Iniciar backend FastAPI**
```bash
cd /home/napo/risk-advisor-backend
poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

2. **Crear viaje activo** (desde frontend o API)
```bash
curl -X POST http://localhost:8000/viajes/ \
  -H "Content-Type: application/json" \
  -d '{"id_conductor": 1, "id_vehiculo": 1}'
```

3. **Iniciar servidor Mi Band en Termux**
```bash
cd /storage/emulated/0/server_mi_band
python servidor_gadgetbridge_oficial.py
```

4. **Configurar integración** (desde navegador en PC/teléfono)
```bash
# Conectar Mi Band
http://<IP_TELEFONO>:5000/conectar

# Configurar backend
http://<IP_TELEFONO>:5000/backend/url/192.168.1.100:8000
http://<IP_TELEFONO>:5000/backend/viaje/123
http://<IP_TELEFONO>:5000/backend/activar

# Activar lectura automática de HR
http://<IP_TELEFONO>:5000/auto/sqlite/activar
```

5. **Verificar funcionamiento**
```bash
# Ver datos en servidor Mi Band
http://<IP_TELEFONO>:5000/datos

# Ver estadísticas de envíos
http://<IP_TELEFONO>:5000/backend/estadisticas

# Probar conexión manualmente
http://<IP_TELEFONO>:5000/backend/test
```

## 📊 Endpoints Disponibles

### Backend (risk-advisor-backend)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/miband/frecuencia` | Recibir frecuencia cardíaca |
| GET | `/docs` | Documentación interactiva |

### Servidor Mi Band

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/backend/viaje/<id>` | Configurar ID de viaje |
| GET | `/backend/activar` | Activar envío automático |
| GET | `/backend/desactivar` | Desactivar envío automático |
| GET | `/backend/url/<url>` | Cambiar URL del backend |
| GET | `/backend/test` | Probar conexión con backend |
| GET | `/backend/estadisticas` | Ver estadísticas de envíos |
| GET | `/config` | Ver configuración completa |
| GET | `/datos` | Ver datos actuales |

## 🔍 Monitoreo y Debugging

### Ver logs en tiempo real

**Servidor Mi Band:**
```bash
# Los logs se muestran automáticamente en la terminal
# Buscar líneas como:
📤 [10:30:45] Enviando HR al backend...
   URL: http://192.168.1.100:8000/miband/frecuencia
   Payload: {'id_viaje': 123, 'frecuencia_cardiaca': 78}
   ✅ Enviado exitosamente: {...}
```

**Backend FastAPI:**
```bash
# Los logs muestran las requests recibidas
INFO:     127.0.0.1:5000 - "POST /miband/frecuencia HTTP/1.1" 200 OK
```

### Verificar base de datos

```sql
-- Ver últimas lecturas de frecuencia cardíaca
SELECT id_lectura, id_viaje, frecuencia_cardiaca, timestamp
FROM lecturas_sensores
WHERE frecuencia_cardiaca IS NOT NULL
ORDER BY timestamp DESC
LIMIT 10;
```

## ⚠️ Solución de Problemas

### Error: "No se pudo conectar con el backend"

**Causa:** IP incorrecta o backend no está corriendo

**Solución:**
1. Verificar que el backend esté corriendo: `http://192.168.1.100:8000/health`
2. Verificar IP con `ip addr` en el servidor
3. Asegurar que teléfono y servidor estén en la misma red WiFi

### Error: "Viaje no encontrado o ya finalizado"

**Causa:** El viaje no existe o ya tiene `fecha_fin`

**Solución:**
1. Crear nuevo viaje activo
2. Verificar ID del viaje: `GET /viajes/`
3. Actualizar ID en servidor Mi Band: `/backend/viaje/<nuevo_id>`

### Error: "Timeout al conectar con el backend"

**Causa:** Firewall bloqueando puerto 8000 o red lenta

**Solución:**
1. Verificar firewall: `sudo ufw allow 8000`
2. Aumentar timeout en `servidor_gadgetbridge_oficial.py` (línea `timeout=5`)

### No se envían datos automáticamente

**Verificar configuración:**
```bash
http://<IP_TELEFONO>:5000/config
```

**Debe mostrar:**
```json
{
  "backend": {
    "url": "http://192.168.1.100:8000",
    "id_viaje": 123,
    "enviar_automatico": true,  // ← Debe ser true
    ...
  },
  "usar_sqlite": true  // ← Debe ser true
}
```

## 📈 Validación de Datos

### Rangos válidos

- **Frecuencia cardíaca:** 30-220 BPM
- **ID viaje:** > 0
- **Timeout:** 5 segundos

### Estructura de datos en BD

```sql
-- Tabla: lecturas_sensores
id_lectura              SERIAL PRIMARY KEY
id_viaje                INTEGER (FK)
timestamp               TIMESTAMP
frecuencia_cardiaca     INTEGER  ← Se guarda aquí
percios                 FLOAT
conteo_cabeceos         INTEGER
conteo_bostezos         INTEGER
latitud                 FLOAT
longitud                FLOAT
```

## 🎯 Mejoras Futuras

- [ ] Reintentos automáticos en caso de fallo
- [ ] Cola de mensajes para envíos offline
- [ ] Compresión de datos para múltiples lecturas
- [ ] Websockets para notificaciones en tiempo real
- [ ] Dashboard en tiempo real para monitoreo

## 📝 Notas Técnicas

- El servidor Mi Band usa Flask (puerto 5000)
- El backend usa FastAPI (puerto 8000)
- La frecuencia cardíaca se lee cada 20 segundos (configurable)
- Los envíos al backend son síncronos con timeout de 5 segundos
- Se guarda estadística de envíos exitosos/fallidos

## 🆘 Soporte

Para problemas o preguntas:
1. Revisar logs del servidor Mi Band
2. Revisar logs del backend FastAPI
3. Verificar conectividad de red
4. Consultar documentación de Gadgetbridge
