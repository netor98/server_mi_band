"""
SERVIDOR DEFINITIVO usando la API OFICIAL de Gadgetbridge
Basado en la documentación oficial de Intents

INSTALACIÓN EN TERMUX:
$ pkg install python
$ pip install flask requests
$ python servidor_gadgetbridge_oficial.py
"""

from flask import Flask, jsonify
from datetime import datetime
import threading
import subprocess
import re
import time
import os
import glob
import requests
from lector_sqlite import leer_datos_miband, MiBandDB

app = Flask(__name__)

# MAC de tu Mi Band 5
DEVICE_MAC = "D5:F1:DD:61:D6:FC"

# Configuración del backend
BACKEND_CONFIG = {
    "url": "http://192.168.1.100:8000",  # 🔧 CAMBIAR POR LA IP DE TU BACKEND
    "id_viaje": None,  # Se configura dinámicamente
    "enviar_automatico": False,  # Activar/desactivar envío automático
    "endpoint": "/miband/frecuencia"
}

# Datos en memoria
datos_miband = {
    "pasos": 0,
    "frecuencia": 0,
    "bateria": 0,
    "ultima_actualizacion": None,
    "mediciones_hr": [],
    "estado_conexion": "desconocido",
    "ultima_sincronizacion": None,
    "exportaciones": [],
    "hr_historial_completo": [],
    "datos_sqlite": None,
    "ultima_lectura_sqlite": None,
    "ultimo_envio_backend": None,
    "envios_exitosos": 0,
    "envios_fallidos": 0
}

# Configuración
CONFIG = {
    "intervalo_sync_hr": 30,  # Sincronizar HR cada 30 segundos
    "auto_sync": False,
    "usar_sqlite": True,  # ✅ Usar SQLite como fuente principal
    "intervalo_sqlite": 20,  # Leer SQLite cada 20 segundos
    "ruta_db_export": "/storage/emulated/0/Download/Gadgetbridge.db",
    "ruta_db_alternativa": "/storage/emulated/0/Gadgetbridge/"
}

# Flags de tipo de datos para ACTIVITY_SYNC (del código fuente de GB)
DATA_TYPES = {
    "HR": "0x00000080",           # TYPE_HEART_RATE
    "ACTIVITY": "0x00000001",     # TYPE_ACTIVITY (pasos, etc)
    "ALL": "0xFFFFFFFF"           # Todos los tipos
}

def enviar_intent(accion, extras=None):
    """Envía un intent a Gadgetbridge"""
    try:
        cmd = ['am', 'broadcast', '-a', accion, '-p', 'nodomain.freeyourgadget.gadgetbridge']
        
        # Agregar extras si existen
        if extras:
            for key, value in extras.items():
                if isinstance(value, bool):
                    cmd.extend(['--ez', key, str(value).lower()])
                elif isinstance(value, int):
                    cmd.extend(['--ei', key, str(value)])
                else:
                    cmd.extend(['--es', key, str(value)])
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"\n📤 [{timestamp}] Intent: {accion.split('.')[-1]}")
        if extras:
            print(f"   Extras: {extras}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        
        if result.returncode == 0 or "Broadcast completed" in result.stdout:
            print(f"   ✅ Enviado exitosamente")
            return True
        else:
            print(f"   ⚠️  Respuesta: {result.stdout}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def conectar_dispositivo():
    """Conecta con la Mi Band"""
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.BLUETOOTH_CONNECT',
        {'EXTRA_DEVICE_ADDRESS': DEVICE_MAC}
    )

def desconectar_dispositivo():
    """Desconecta la Mi Band"""
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.BLUETOOTH_DISCONNECT',
        {'EXTRA_DEVICE_ADDRESS': DEVICE_MAC}
    )

def sincronizar_hr():
    """Sincroniza SOLO datos de frecuencia cardíaca"""
    # Usar el flag TYPE_HEART_RATE = 0x00000080
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.command.ACTIVITY_SYNC',
        {'dataTypesHex': DATA_TYPES['HR']}
    )

def sincronizar_actividad():
    """Sincroniza datos de actividad (pasos)"""
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.command.ACTIVITY_SYNC',
        {'dataTypesHex': DATA_TYPES['ACTIVITY']}
    )

def sincronizar_todo():
    """Sincroniza TODOS los datos"""
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.command.ACTIVITY_SYNC',
        {'dataTypesHex': DATA_TYPES['ALL']}
    )

def exportar_base_datos():
    """Exporta la base de datos de Gadgetbridge"""
    return enviar_intent('nodomain.freeyourgadget.gadgetbridge.command.TRIGGER_EXPORT')

def enviar_hr_a_backend(frecuencia_cardiaca):
    """Envía la frecuencia cardíaca al backend risk-advisor-backend"""
    if not BACKEND_CONFIG["enviar_automatico"]:
        return False
    
    if not BACKEND_CONFIG["id_viaje"]:
        print("⚠️  No hay ID de viaje configurado. Usa /backend/viaje/<id>")
        return False
    
    try:
        timestamp = datetime.now().strftime("%H:%M:%S")
        url = f"{BACKEND_CONFIG['url']}{BACKEND_CONFIG['endpoint']}"
        
        payload = {
            "id_viaje": BACKEND_CONFIG["id_viaje"],
            "frecuencia_cardiaca": frecuencia_cardiaca
        }
        
        print(f"\n📤 [{timestamp}] Enviando HR al backend...")
        print(f"   URL: {url}")
        print(f"   Payload: {payload}")
        
        response = requests.post(url, json=payload, timeout=5)
        
        if response.status_code == 200:
            datos_miband["ultimo_envio_backend"] = datetime.now().isoformat()
            datos_miband["envios_exitosos"] += 1
            print(f"   ✅ Enviado exitosamente: {response.json()}")
            return True
        else:
            datos_miband["envios_fallidos"] += 1
            print(f"   ❌ Error {response.status_code}: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        datos_miband["envios_fallidos"] += 1
        print(f"   ⏱️  Timeout al conectar con el backend")
        return False
    except requests.exceptions.ConnectionError:
        datos_miband["envios_fallidos"] += 1
        print(f"   🔌 No se pudo conectar con el backend en {BACKEND_CONFIG['url']}")
        return False
    except Exception as e:
        datos_miband["envios_fallidos"] += 1
        print(f"   ❌ Error inesperado: {e}")
        return False

def buscar_db_exportada():
    """Busca el archivo .db más reciente en las rutas posibles"""
    rutas_posibles = [
        CONFIG['ruta_db_export'],
        CONFIG['ruta_db_alternativa'],
        "/storage/emulated/0/",
        "/sdcard/Gadgetbridge/",
        "/sdcard/Android/data/nodomain.freeyourgadget.gadgetbridge/files/"
    ]
    
    db_encontradas = []
    
    for ruta in rutas_posibles:
        try:
            # Buscar archivos .db
            patron = os.path.join(ruta, "**/*.db")
            archivos = glob.glob(patron, recursive=True)
            
            # Buscar específicamente gadgetbridge.db
            if os.path.exists(os.path.join(ruta, "gadgetbridge.db")):
                archivos.append(os.path.join(ruta, "gadgetbridge.db"))
            
            for archivo in archivos:
                if 'gadgetbridge' in archivo.lower():
                    db_encontradas.append({
                        "ruta": archivo,
                        "timestamp": os.path.getmtime(archivo)
                    })
        except Exception as e:
            pass
    
    # Ordenar por más reciente
    if db_encontradas:
        db_encontradas.sort(key=lambda x: x['timestamp'], reverse=True)
        return db_encontradas[0]['ruta']
    
    return None

def leer_sqlite():
    """Lee datos de la base de datos SQLite de Gadgetbridge"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    
    # Buscar la BD más reciente
    ruta_db = buscar_db_exportada()
    
    if not ruta_db:
        print(f"⚠️  [{timestamp}] No se encontró archivo .db")
        return None
    
    try:
        print(f"📖 [{timestamp}] Leyendo SQLite: {ruta_db}")
        datos = leer_datos_miband(ruta_db)
        
        if datos:
            # Actualizar datos_miband con info de SQLite
            if datos['hr_actual']:
                hr_valor = datos['hr_actual']['hr']
                datos_miband['frecuencia'] = hr_valor
                datos_miband['ultima_actualizacion'] = datos['hr_actual']['timestamp']
                print(f"   💓 HR: {hr_valor} bpm")
                
                # 🚀 ENVIAR AL BACKEND
                enviar_hr_a_backend(hr_valor)
            
            datos_miband['pasos'] = datos['pasos']
            print(f"   👣 Pasos: {datos['pasos']:,}")
            
            if datos['bateria']:
                datos_miband['bateria'] = datos['bateria']['battery']
                print(f"   🔋 Batería: {datos['bateria']['battery']}%")
            
            datos_miband['hr_historial_completo'] = datos['hr_historial']
            datos_miband['datos_sqlite'] = datos
            datos_miband['ultima_lectura_sqlite'] = datetime.now().isoformat()
            
            return datos
    except Exception as e:
        print(f"❌ [{timestamp}] Error leyendo SQLite: {e}")
        return None

def leer_caracteristica_gatt(uuid_caracteristica):
    """Lee una característica BLE específica"""
    return enviar_intent(
        'nodomain.freeyourgadget.gadgetbridge.ble_api.commands.CHARACTERISTIC_READ',
        {
            'EXTRA_DEVICE_ADDRESS': DEVICE_MAC,
            'EXTRA_CHARACTERISTIC_UUID': uuid_caracteristica
        }
    )

# UUIDs útiles de la Mi Band 5
UUIDS = {
    "BATTERY": "00002a19-0000-1000-8000-00805f9b34fb",
    "HEART_RATE": "00002a37-0000-1000-8000-00805f9b34fb",
    "STEPS": "00000007-0000-3512-2118-0009af100700"
}

# ============ ENDPOINTS HTTP ============

@app.route('/datos')
def obtener_datos():
    """Ver todos los datos actuales"""
    return jsonify(datos_miband)

@app.route('/conectar')
def endpoint_conectar():
    """Conectar con la Mi Band"""
    conectar_dispositivo()
    return jsonify({"status": "Conexión solicitada", "mac": DEVICE_MAC})

@app.route('/desconectar')
def endpoint_desconectar():
    """Desconectar la Mi Band"""
    desconectar_dispositivo()
    return jsonify({"status": "Desconexión solicitada"})

@app.route('/hr/sync')
def endpoint_sync_hr():
    """Sincronizar frecuencia cardíaca (método oficial)"""
    print("\n🎯 Sincronizando HR con ACTIVITY_SYNC (flag 0x00000080)")
    sincronizar_hr()
    return jsonify({
        "status": "Sincronización de HR solicitada",
        "metodo": "ACTIVITY_SYNC",
        "flag": DATA_TYPES['HR']
    })

@app.route('/hr/leer_gatt')
def endpoint_leer_hr_gatt():
    """Leer HR directamente vía GATT BLE"""
    print("\n🎯 Leyendo HR vía CHARACTERISTIC_READ")
    leer_caracteristica_gatt(UUIDS['HEART_RATE'])
    return jsonify({
        "status": "Lectura GATT solicitada",
        "uuid": UUIDS['HEART_RATE']
    })

@app.route('/sync/actividad')
def endpoint_sync_actividad():
    """Sincronizar datos de actividad (pasos)"""
    sincronizar_actividad()
    return jsonify({"status": "Sincronización de actividad solicitada"})

@app.route('/sync/todo')
def endpoint_sync_todo():
    """Sincronizar TODOS los datos"""
    sincronizar_todo()
    return jsonify({"status": "Sincronización completa solicitada"})

@app.route('/bateria/leer')
def endpoint_leer_bateria():
    """Leer batería vía GATT"""
    leer_caracteristica_gatt(UUIDS['BATTERY'])
    return jsonify({"status": "Lectura de batería solicitada"})

@app.route('/sqlite/leer')
def endpoint_leer_sqlite():
    """Leer datos directamente de SQLite"""
    datos = leer_sqlite()
    if datos:
        return jsonify({
            "status": "Lectura exitosa",
            "datos": datos
        })
    else:
        return jsonify({"error": "No se pudo leer SQLite"})

@app.route('/sqlite/ciclo')
def endpoint_ciclo_sqlite():
    """Ejecuta un ciclo completo: exportar → esperar → leer"""
    print("\n🔄 Ciclo completo: EXPORT → WAIT → READ")
    
    # 1. Exportar
    exportar_base_datos()
    print("   1/3 Exportación solicitada")
    
    # 2. Esperar
    time.sleep(3)
    print("   2/3 Esperando...")
    
    # 3. Leer
    datos = leer_sqlite()
    print("   3/3 Lectura completada")
    
    if datos:
        return jsonify({
            "status": "Ciclo completado",
            "datos": datos
        })
    else:
        return jsonify({"error": "No se pudo leer SQLite después de exportar"})

@app.route('/auto/sqlite/activar')
def endpoint_auto_sqlite_activar():
    """Activar ciclo automático de SQLite"""
    CONFIG["usar_sqlite"] = True
    return jsonify({
        "status": "Ciclo SQLite activado",
        "intervalo": CONFIG["intervalo_sqlite"]
    })

@app.route('/auto/sqlite/desactivar')
def endpoint_auto_sqlite_desactivar():
    """Desactivar ciclo automático"""
    CONFIG["usar_sqlite"] = False
    return jsonify({"status": "Ciclo SQLite desactivado"})

@app.route('/auto/sqlite/intervalo/<segundos>')
def endpoint_sqlite_intervalo(segundos):
    """Cambiar intervalo del ciclo SQLite"""
    try:
        intervalo = int(segundos)
        if intervalo < 10:
            return jsonify({"error": "Intervalo mínimo: 10 segundos"})
        CONFIG["intervalo_sqlite"] = intervalo
        return jsonify({"status": "Intervalo actualizado", "intervalo": intervalo})
    except:
        return jsonify({"error": "Intervalo inválido"})

@app.route('/auto/activar')
def endpoint_auto_activar():
    """Activar sincronización automática de HR"""
    CONFIG["auto_sync"] = True
    return jsonify({
        "status": "Auto-sync activado",
        "intervalo": CONFIG["intervalo_sync_hr"]
    })

@app.route('/auto/desactivar')
def endpoint_auto_desactivar():
    """Desactivar sincronización automática"""
    CONFIG["auto_sync"] = False
    return jsonify({"status": "Auto-sync desactivado"})

@app.route('/backend/viaje/<id_viaje>')
def endpoint_backend_viaje(id_viaje):
    """Configurar ID de viaje para enviar al backend"""
    try:
        BACKEND_CONFIG["id_viaje"] = int(id_viaje)
        return jsonify({
            "status": "ID de viaje configurado",
            "id_viaje": BACKEND_CONFIG["id_viaje"],
            "backend_url": BACKEND_CONFIG["url"]
        })
    except:
        return jsonify({"error": "ID de viaje inválido"})

@app.route('/backend/activar')
def endpoint_backend_activar():
    """Activar envío automático al backend"""
    BACKEND_CONFIG["enviar_automatico"] = True
    return jsonify({
        "status": "Envío automático ACTIVADO",
        "url": BACKEND_CONFIG["url"],
        "id_viaje": BACKEND_CONFIG["id_viaje"]
    })

@app.route('/backend/desactivar')
def endpoint_backend_desactivar():
    """Desactivar envío automático al backend"""
    BACKEND_CONFIG["enviar_automatico"] = False
    return jsonify({"status": "Envío automático DESACTIVADO"})

@app.route('/backend/url/<path:nueva_url>')
def endpoint_backend_url(nueva_url):
    """Cambiar URL del backend"""
    # Agregar http:// si no lo tiene
    if not nueva_url.startswith('http'):
        nueva_url = 'http://' + nueva_url
    
    BACKEND_CONFIG["url"] = nueva_url
    return jsonify({
        "status": "URL actualizada",
        "url": BACKEND_CONFIG["url"]
    })

@app.route('/backend/test')
def endpoint_backend_test():
    """Probar conexión con el backend"""
    if not BACKEND_CONFIG["id_viaje"]:
        return jsonify({"error": "No hay ID de viaje configurado"})
    
    # Enviar HR de prueba (75 bpm)
    hr_prueba = 75
    exito = enviar_hr_a_backend(hr_prueba)
    
    return jsonify({
        "test": "enviado",
        "hr_prueba": hr_prueba,
        "exito": exito,
        "url": BACKEND_CONFIG["url"],
        "id_viaje": BACKEND_CONFIG["id_viaje"]
    })

@app.route('/backend/estadisticas')
def endpoint_backend_estadisticas():
    """Ver estadísticas de envíos al backend"""
    return jsonify({
        "envios_exitosos": datos_miband["envios_exitosos"],
        "envios_fallidos": datos_miband["envios_fallidos"],
        "ultimo_envio": datos_miband["ultimo_envio_backend"],
        "configuracion": BACKEND_CONFIG
    })

@app.route('/auto/intervalo/<segundos>')
def endpoint_auto_intervalo(segundos):
    """Cambiar intervalo de auto-sync"""
    try:
        intervalo = int(segundos)
        if intervalo < 10:
            return jsonify({"error": "Intervalo mínimo: 10 segundos"})
        CONFIG["intervalo_sync_hr"] = intervalo
        return jsonify({"status": "Intervalo actualizado", "intervalo": intervalo})
    except:
        return jsonify({"error": "Intervalo inválido"})

@app.route('/config')
def endpoint_config():
    """Ver configuración"""
    return jsonify({
        "mac": DEVICE_MAC,
        "auto_sync": CONFIG["auto_sync"],
        "intervalo_sync": CONFIG["intervalo_sync_hr"],
        "usar_sqlite": CONFIG["usar_sqlite"],
        "intervalo_sqlite": CONFIG["intervalo_sqlite"],
        "ultima_lectura_sqlite": datos_miband.get("ultima_lectura_sqlite"),
        "ultimas_mediciones_hr": datos_miband["mediciones_hr"][-10:],
        "backend": {
            "url": BACKEND_CONFIG["url"],
            "id_viaje": BACKEND_CONFIG["id_viaje"],
            "enviar_automatico": BACKEND_CONFIG["enviar_automatico"],
            "envios_exitosos": datos_miband["envios_exitosos"],
            "envios_fallidos": datos_miband["envios_fallidos"],
            "ultimo_envio": datos_miband["ultimo_envio_backend"]
        }
    })

@app.route('/db/exportar')
def endpoint_exportar_db():
    """Exportar base de datos de Gadgetbridge"""
    exportar_base_datos()
    return jsonify({
        "status": "Exportación solicitada",
        "ruta_esperada": CONFIG['ruta_db_export']
    })

# ============ WORKERS EN BACKGROUND ============

def worker_ciclo_sqlite():
    """Worker que ejecuta ciclo SQLite automáticamente"""
    print("🤖 Worker de ciclo SQLite iniciado")
    
    while True:
        if CONFIG["usar_sqlite"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n⏰ [{timestamp}] Ciclo SQLite automático")
            
            # 1. Exportar
            exportar_base_datos()
            
            # 2. Esperar
            time.sleep(3)
            
            # 3. Leer
            leer_sqlite()
        
        time.sleep(CONFIG["intervalo_sqlite"])

def worker_auto_sync():
    """Worker que sincroniza HR automáticamente"""
    print("🤖 Worker de auto-sync iniciado")
    
    while True:
        if CONFIG["auto_sync"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n⏰ [{timestamp}] Auto-sync de HR")
            sincronizar_hr()
        
        time.sleep(CONFIG["intervalo_sync_hr"])

def capturar_broadcasts():
    """Captura los broadcasts que GADGETBRIDGE EMITE"""
    print("📡 Escuchando broadcasts de Gadgetbridge...")
    
    # Limpiar logcat
    subprocess.run(['logcat', '-c'], capture_output=True)
    
    # Capturar broadcasts y logs de Gadgetbridge
    cmd = ['logcat', '-v', 'time', 
           'ActivityManager:I',      # Para ver los broadcasts
           'GBApplication:V',         # Logs de Gadgetbridge
           'GB:V',
           'Gadgetbridge:V',
           'MiBandSupport:V',
           'HuamiSupport:V',
           '*:S']
    
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, bufsize=1)
    
    for line in process.stdout:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line_lower = line.lower()
        
        # Detectar broadcast de BLUETOOTH_CONNECTED
        if 'bluetooth_connected' in line_lower:
            datos_miband["estado_conexion"] = "conectado"
            print(f"🟢 [{timestamp}] Dispositivo CONECTADO")
        
        # Detectar broadcast de ACTIVITY_SYNC_FINISH
        if 'activity_sync_finish' in line_lower:
            datos_miband["ultima_sincronizacion"] = datetime.now().isoformat()
            print(f"✅ [{timestamp}] Sincronización COMPLETADA")
        
        # Detectar broadcast de DATABASE_EXPORT_SUCCESS
        if 'database_export_success' in line_lower:
            print(f"✅ [{timestamp}] Exportación de BD exitosa")
            datos_miband["exportaciones"].append(datetime.now().isoformat())
        
        # Detectar broadcast de CHARACTERISTIC_CHANGED (respuesta de GATT)
        if 'characteristic_changed' in line_lower:
            print(f"📥 [{timestamp}] Característica GATT cambió")
            # Buscar el payload en hex
            match = re.search(r'extra_payload[=:]\s*([0-9a-f\s]+)', line_lower)
            if match:
                payload = match.group(1).strip()
                print(f"   Payload: {payload}")
        
        # Parsear datos de HR en los logs
        if 'heart' in line_lower or 'bpm' in line_lower:
            match = re.search(r'(?:heart.*?rate|hr|bpm)[:\s=]+(\d+)', line, re.IGNORECASE)
            if match:
                hr = int(match.group(1))
                if 30 < hr < 220:
                    datos_miband["frecuencia"] = hr
                    datos_miband["ultima_actualizacion"] = datetime.now().isoformat()
                    datos_miband["mediciones_hr"].append({
                        "valor": hr,
                        "timestamp": datetime.now().isoformat()
                    })
                    if len(datos_miband["mediciones_hr"]) > 100:
                        datos_miband["mediciones_hr"].pop(0)
                    print(f"💓 [{timestamp}] HR: {hr} bpm")
                    
                    # 🚀 ENVIAR AL BACKEND
                    enviar_hr_a_backend(hr)
        
        # Parsear batería
        elif 'battery' in line_lower:
            match = re.search(r'(?:level|battery)[:\s=]+(\d+)', line, re.IGNORECASE)
            if match:
                bat = int(match.group(1))
                if 0 < bat <= 100:
                    datos_miband["bateria"] = bat
                    datos_miband["ultima_actualizacion"] = datetime.now().isoformat()
                    print(f"🔋 [{timestamp}] Batería: {bat}%")
        
        # Parsear pasos
        elif 'step' in line_lower:
            match = re.search(r'step[s]?[:\s=]+(\d+)', line, re.IGNORECASE)
            if match:
                pasos = int(match.group(1))
                if pasos >= 0:
                    datos_miband["pasos"] = pasos
                    datos_miband["ultima_actualizacion"] = datetime.now().isoformat()
                    print(f"👣 [{timestamp}] Pasos: {pasos:,}")

if __name__ == '__main__':
    print("\n" + "=" * 70)
    print("   SERVIDOR GADGETBRIDGE - API OFICIAL + SQLite + BACKEND")
    print("=" * 70)
    print(f"\n📱 Dispositivo: {DEVICE_MAC}")
    print(f"🚀 Backend: {BACKEND_CONFIG['url']}")
    print("\n🎯 MÉTODOS DISPONIBLES:")
    print("  ✅ SQLite (RECOMENDADO) - Ciclo: Export → Wait → Read")
    print("  ✅ ACTIVITY_SYNC con flag 0x00000080 (HR)")
    print("  ✅ CHARACTERISTIC_READ/CHANGED (GATT BLE)")
    print("  ✅ TRIGGER_EXPORT (exportar BD)")
    print("  ✅ POST automático al backend risk-advisor-backend")
    print("\n🌐 ENDPOINTS BACKEND (NUEVOS):")
    print("  GET /backend/viaje/<id>      → Configurar ID de viaje")
    print("  GET /backend/activar         → Activar envío automático")
    print("  GET /backend/desactivar      → Desactivar envío automático")
    print("  GET /backend/url/<url>       → Cambiar URL del backend")
    print("  GET /backend/test            → Probar conexión con backend")
    print("  GET /backend/estadisticas    → Ver estadísticas de envíos")
    print("\n🌐 ENDPOINTS SQLite:")
    print("  GET /sqlite/ciclo            → Ciclo completo manual")
    print("  GET /sqlite/leer             → Leer SQLite ahora")
    print("  GET /auto/sqlite/activar     → Auto-ciclo SQLite")
    print("  GET /auto/sqlite/desactivar  → Desactivar auto-ciclo")
    print("  GET /auto/sqlite/intervalo/<seg> → Cambiar intervalo")
    print("\n🌐 ENDPOINTS GENERALES:")
    print("  GET /hr/sync           → Sincronizar HR (método oficial)")
    print("  GET /sync/todo         → Sincronizar todos los datos")
    print("  GET /datos             → Ver datos actuales")
    print("  GET /config            → Ver configuración completa")
    print("\n💡 FLUJO COMPLETO RECOMENDADO:")
    print("  1. http://<IP>:5000/conectar")
    print("  2. http://<IP>:5000/backend/url/192.168.1.XXX:8000")
    print("  3. http://<IP>:5000/backend/viaje/<ID_VIAJE>")
    print("  4. http://<IP>:5000/backend/activar")
    print("  5. http://<IP>:5000/auto/sqlite/activar")
    print("  6. http://<IP>:5000/datos (ver datos + envíos)")
    print("=" * 70 + "\n")
    
    # Iniciar worker de ciclo SQLite (PRINCIPAL)
    sqlite_thread = threading.Thread(target=worker_ciclo_sqlite, daemon=True)
    sqlite_thread.start()
    
    # Iniciar worker de auto-sync (secundario)
    sync_thread = threading.Thread(target=worker_auto_sync, daemon=True)
    sync_thread.start()
    
    # Iniciar captura de broadcasts
    broadcast_thread = threading.Thread(target=capturar_broadcasts, daemon=True)
    broadcast_thread.start()
    
    print("🚀 Servidor iniciado en puerto 5000")
    print("📖 Ciclo SQLite: " + ("✅ ACTIVADO" if CONFIG["usar_sqlite"] else "❌ Desactivado"))
    print(f"⏱️  Intervalo: {CONFIG['intervalo_sqlite']}s\n")
    
    app.run(host='0.0.0.0', port=5000, debug=False)
