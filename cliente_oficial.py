"""
CLIENTE OFICIAL - Para servidor_gadgetbridge_oficial.py
Usa los intents oficiales de Gadgetbridge
"""

import requests
import time
from datetime import datetime

IP_TELEFONO = "192.168.100.48"  # ← EDITA ESTO
PUERTO = 5000
BASE_URL = f"http://{IP_TELEFONO}:{PUERTO}"

def mostrar_datos():
    """Muestra datos actuales"""
    try:
        r = requests.get(f"{BASE_URL}/datos", timeout=3)
        if r.status_code == 200:
            datos = r.json()
            print(f"\n{'='*50}")
            print(f"  👣 Pasos:      {datos['pasos']:,}")
            print(f"  💓 Frecuencia: {datos['frecuencia']} bpm")
            print(f"  🔋 Batería:    {datos['bateria']}%")
            print(f"  🔗 Conexión:   {datos.get('estado_conexion', 'desconocido')}")
            if datos.get('ultima_actualizacion'):
                print(f"  🕐 Actualiz:   {datos['ultima_actualizacion']}")
            if datos.get('ultima_sincronizacion'):
                print(f"  🔄 Última sync: {datos['ultima_sincronizacion']}")
            print(f"{'='*50}")
            return True
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def monitor_hr_continuo():
    """Monitor continuo de HR"""
    print("\n" + "="*50)
    print("  MONITOR CONTINUO DE FRECUENCIA CARDÍACA")
    print("="*50)
    print("\n📊 Mostrando mediciones en tiempo real...")
    print("🛑 Presiona Ctrl+C para detener\n")
    
    ultima_hr = None
    
    try:
        while True:
            r = requests.get(f"{BASE_URL}/datos", timeout=3)
            if r.status_code == 200:
                datos = r.json()
                hr_actual = datos.get('frecuencia', 0)
                
                if hr_actual > 0 and hr_actual != ultima_hr:
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    print(f"[{timestamp}] 💓 {hr_actual} bpm")
                    ultima_hr = hr_actual
            
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n✅ Monitor detenido")

def menu_principal():
    """Menú interactivo"""
    print("\n" + "="*70)
    print("  CLIENTE - Mi Band 5 via Gadgetbridge API Oficial")
    print("="*70)
    print(f"📡 Servidor: {BASE_URL}\n")
    
    while True:
        print("\n" + "="*70)
        print("📊 CONSULTAS:")
        print("  1. Ver datos actuales")
        print("  2. Monitor continuo de HR")
        print("  3. Ver configuración")
        print("\n� SQLITE (RECOMENDADO - Más confiable):")
        print("  4. 🔄 Ciclo SQLite manual (Export→Wait→Read)")
        print("  5. 📖 Leer SQLite ahora")
        print("  6. ✅ Activar ciclo automático SQLite")
        print("  7. ⏸️  Desactivar ciclo automático")
        print("  8. ⏱️  Cambiar intervalo SQLite")
        print("\n� SINCRONIZACIÓN (Método Intents):")
        print("  9. Sincronizar HR (flag 0x00000080)")
        print(" 10. Sincronizar actividad (pasos)")
        print(" 11. Sincronizar TODO")
        print("\n📡 LECTURA DIRECTA (BLE GATT):")
        print(" 12. Leer HR vía GATT")
        print(" 13. Leer batería vía GATT")
        print("\n🔧 OTROS:")
        print(" 14. 🔗 Conectar dispositivo")
        print(" 15. 🔌 Desconectar dispositivo")
        print(" 16. 💾 Exportar base de datos")
        print("\n  0. Salir")
        print("="*70)
        
        op = input("\n👉 Opción: ").strip()
        
        if op == "1":
            print("\n📊 Consultando datos...")
            mostrar_datos()
        
        elif op == "2":
            monitor_hr_continuo()
        
        elif op == "3":
            print("\n⚙️  Consultando configuración...")
            try:
                r = requests.get(f"{BASE_URL}/config", timeout=3)
                if r.status_code == 200:
                    cfg = r.json()
                    print(f"\n  MAC: {cfg['mac']}")
                    print(f"  Ciclo SQLite: {'✅ Activado' if cfg.get('usar_sqlite') else '❌ Desactivado'}")
                    print(f"  Intervalo SQLite: {cfg.get('intervalo_sqlite', 0)}s")
                    if cfg.get('ultima_lectura_sqlite'):
                        print(f"  Última lectura SQLite: {cfg['ultima_lectura_sqlite']}")
                    print(f"  Auto-sync Intents: {'✅ Activado' if cfg['auto_sync'] else '❌ Desactivado'}")
                    print(f"  Intervalo sync: {cfg['intervalo_sync']}s")
                    if cfg.get('ultimas_mediciones_hr'):
                        print(f"\n  Últimas mediciones HR:")
                        for med in cfg['ultimas_mediciones_hr'][-5:]:
                            print(f"    - {med['valor']} bpm @ {med['timestamp']}")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "4":
            print("\n🔄 Ejecutando ciclo SQLite completo...")
            try:
                r = requests.get(f"{BASE_URL}/sqlite/ciclo", timeout=10)
                if r.status_code == 200:
                    resultado = r.json()
                    if 'error' in resultado:
                        print(f"❌ {resultado['error']}")
                    else:
                        print("✅ Ciclo completado")
                        if 'datos' in resultado:
                            datos_sql = resultado['datos']
                            if datos_sql.get('hr_actual'):
                                print(f"   💓 HR: {datos_sql['hr_actual']['hr']} bpm")
                            print(f"   👣 Pasos: {datos_sql.get('pasos', 0):,}")
                            if datos_sql.get('bateria'):
                                print(f"   🔋 Batería: {datos_sql['bateria']['battery']}%")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "5":
            print("\n📖 Leyendo SQLite...")
            try:
                r = requests.get(f"{BASE_URL}/sqlite/leer", timeout=5)
                if r.status_code == 200:
                    resultado = r.json()
                    if 'error' in resultado:
                        print(f"❌ {resultado['error']}")
                    else:
                        print("✅ Lectura exitosa")
                        mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "6":
            print("\n✅ Activando ciclo automático SQLite...")
            try:
                r = requests.get(f"{BASE_URL}/auto/sqlite/activar", timeout=3)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ {info['status']}")
                    print(f"   Intervalo: {info['intervalo']}s")
                    print("   💡 El servidor exportará y leerá la BD automáticamente")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "7":
            print("\n⏸️  Desactivando ciclo SQLite...")
            try:
                r = requests.get(f"{BASE_URL}/auto/sqlite/desactivar", timeout=3)
                if r.status_code == 200:
                    print("✅ Ciclo SQLite desactivado")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "8":
            intervalo = input("\n⏱️  Intervalo en segundos (mínimo 10): ").strip()
            try:
                r = requests.get(f"{BASE_URL}/auto/sqlite/intervalo/{intervalo}", timeout=3)
                if r.status_code == 200:
                    info = r.json()
                    if 'error' in info:
                        print(f"❌ {info['error']}")
                    else:
                        print(f"✅ Intervalo: {info['intervalo']}s")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "9":
            print("\n💓 Sincronizando HR (ACTIVITY_SYNC)...")
            try:
                r = requests.get(f"{BASE_URL}/hr/sync", timeout=5)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ {info['status']}")
                    print(f"   Método: {info['metodo']}")
                    print(f"   Flag: {info['flag']}")
                    print("   ⏳ Esperando 10 segundos...")
                    time.sleep(10)
                    mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "5":
            print("\n👣 Sincronizando actividad...")
            try:
                r = requests.get(f"{BASE_URL}/sync/actividad", timeout=5)
                if r.status_code == 200:
                    print("✅ Sincronización iniciada")
                    time.sleep(5)
                    mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "6":
            print("\n🔄 Sincronizando TODOS los datos...")
            try:
                r = requests.get(f"{BASE_URL}/sync/todo", timeout=5)
                if r.status_code == 200:
                    print("✅ Sincronización completa iniciada")
                    time.sleep(10)
                    mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "7":
            print("\n📡 Leyendo HR vía GATT BLE...")
            try:
                r = requests.get(f"{BASE_URL}/hr/leer_gatt", timeout=5)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ Lectura GATT solicitada")
                    print(f"   UUID: {info['uuid']}")
                    print("   ⏳ Esperando respuesta...")
                    time.sleep(8)
                    mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "8":
            print("\n🔋 Leyendo batería vía GATT...")
            try:
                r = requests.get(f"{BASE_URL}/bateria/leer", timeout=5)
                if r.status_code == 200:
                    print("✅ Lectura solicitada")
                    time.sleep(3)
                    mostrar_datos()
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "9":
            print("\n✅ Activando auto-sync de HR...")
            try:
                r = requests.get(f"{BASE_URL}/auto/activar", timeout=3)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ {info['status']}")
                    print(f"   Intervalo: {info['intervalo']}s")
                    print("   💡 El servidor sincronizará HR automáticamente")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "10":
            print("\n⏸️  Desactivando auto-sync...")
            try:
                r = requests.get(f"{BASE_URL}/auto/desactivar", timeout=3)
                if r.status_code == 200:
                    print("✅ Auto-sync desactivado")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "11":
            intervalo = input("\n⏱️  Intervalo en segundos (mínimo 10): ").strip()
            try:
                r = requests.get(f"{BASE_URL}/auto/intervalo/{intervalo}", timeout=3)
                if r.status_code == 200:
                    info = r.json()
                    if 'error' in info:
                        print(f"❌ {info['error']}")
                    else:
                        print(f"✅ Intervalo: {info['intervalo']}s")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "12":
            print("\n🔗 Conectando dispositivo...")
            try:
                r = requests.get(f"{BASE_URL}/conectar", timeout=3)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ {info['status']}")
                    print(f"   MAC: {info['mac']}")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "13":
            print("\n🔌 Desconectando...")
            try:
                r = requests.get(f"{BASE_URL}/desconectar", timeout=3)
                if r.status_code == 200:
                    print("✅ Desconexión solicitada")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "14":
            print("\n💾 Exportando base de datos...")
            try:
                r = requests.get(f"{BASE_URL}/db/exportar", timeout=5)
                if r.status_code == 200:
                    info = r.json()
                    print(f"✅ {info['status']}")
                    print(f"   Ruta: {info['ruta_esperada']}")
                    print("   💡 Busca el archivo en esa carpeta")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        elif op == "0":
            print("\n👋 ¡Hasta luego!")
            break
        
        else:
            print("\n❌ Opción inválida")

if __name__ == "__main__":
    print("🔍 Probando conexión al servidor...")
    try:
        r = requests.get(f"{BASE_URL}/datos", timeout=3)
        if r.status_code == 200:
            print("✅ Conectado exitosamente\n")
            menu_principal()
        else:
            print(f"❌ Error: código {r.status_code}")
    except Exception as e:
        print(f"❌ No se puede conectar a {BASE_URL}")
        print(f"   Error: {e}")
        print("\n💡 Verifica:")
        print("  1. El servidor está corriendo en Termux")
        print("  2. La IP es correcta (edita línea 9)")
        print("  3. Ambos dispositivos en misma WiFi")
