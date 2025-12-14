"""
Lector de la base de datos SQLite de Gadgetbridge
Extrae HR, pasos, batería, sueño, etc.
"""

import sqlite3
from datetime import datetime, timedelta

class MiBandDB:
    def __init__(self, ruta_db):
        self.ruta_db = ruta_db
        self.conn = None
        self.c = None
    
    def conectar(self):
        """Conecta a la base de datos"""
        try:
            self.conn = sqlite3.connect(self.ruta_db)
            self.c = self.conn.cursor()
            return True
        except Exception as e:
            print(f"❌ Error conectando a BD: {e}")
            return False
    
    def cerrar(self):
        """Cierra la conexión"""
        if self.conn:
            self.conn.close()
    
    def get_last_hr(self):
        """Obtiene la última medición de HR"""
        try:
            # HR está en MI_BAND_ACTIVITY_SAMPLE, campo heart_rate
            self.c.execute("""
                SELECT timestamp, heart_rate 
                FROM MI_BAND_ACTIVITY_SAMPLE 
                WHERE heart_rate > 0 
                ORDER BY timestamp DESC 
                LIMIT 1
            """)
            row = self.c.fetchone()
            if row:
                return {
                    "timestamp": datetime.fromtimestamp(row[0]).isoformat(),
                    "hr": row[1],
                    "timestamp_unix": row[0]
                }
        except Exception as e:
            print(f"⚠️ Error leyendo HR: {e}")
            return None
    
    def get_hr_history(self, limit=50):
        """Obtiene historial de HR"""
        try:
            # Obtener las últimas N mediciones donde heart_rate > 0
            self.c.execute("""
                SELECT timestamp, heart_rate 
                FROM MI_BAND_ACTIVITY_SAMPLE 
                WHERE heart_rate > 0 
                ORDER BY timestamp DESC 
                LIMIT ?
            """, (limit,))
            rows = self.c.fetchall()
            return [
                {
                    "timestamp": datetime.fromtimestamp(r[0]).isoformat(),
                    "hr": r[1]
                } for r in rows
            ]
        except Exception as e:
            print(f"⚠️ Error leyendo historial HR: {e}")
            return []
    
    def get_steps_today(self):
        """Obtiene pasos del día actual"""
        try:
            # Timestamp de hoy a las 00:00
            hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            ts_hoy = int(hoy.timestamp())
            
            # Obtener el máximo de steps (es acumulativo)
            self.c.execute("""
                SELECT MAX(steps)
                FROM MI_BAND_ACTIVITY_SAMPLE
                WHERE timestamp >= ?
            """, (ts_hoy,))
            row = self.c.fetchone()
            return row[0] if row[0] else 0
        except Exception as e:
            print(f"⚠️ Error leyendo pasos: {e}")
            return 0
    
    def get_activity_summary(self, limit=20):
        """Obtiene resumen de actividad reciente (HR + pasos + intensidad)"""
        try:
            self.c.execute("""
                SELECT timestamp, steps, heart_rate, raw_intensity, raw_kind
                FROM MI_BAND_ACTIVITY_SAMPLE
                WHERE timestamp >= ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (int((datetime.now() - timedelta(hours=2)).timestamp()), limit))
            
            rows = self.c.fetchall()
            return [
                {
                    "timestamp": datetime.fromtimestamp(r[0]).isoformat(),
                    "pasos": r[1],
                    "hr": r[2] if r[2] > 0 else None,
                    "raw_intensity": r[3],
                    "raw_kind": r[4]
                } for r in rows
            ]
        except Exception as e:
            print(f"⚠️ Error leyendo actividad: {e}")
            return []
    
    def get_battery(self):
        """Obtiene nivel de batería"""
        try:
            # Tabla correcta: BATTERY_LEVEL
            self.c.execute("SELECT timestamp, level FROM BATTERY_LEVEL ORDER BY timestamp DESC LIMIT 1")
            row = self.c.fetchone()
            if row:
                return {
                    "timestamp": datetime.fromtimestamp(row[0]).isoformat(),
                    "battery": row[1]
                }
        except Exception as e:
            print(f"⚠️ Error leyendo batería: {e}")
            return None
    
    def get_sleep_last_night(self):
        """Obtiene datos de sueño de la última noche"""
        # NOTA: Gadgetbridge no parece usar una tabla SLEEP_DATA genérica
        # Los datos de sueño están en tablas específicas como:
        # - HUAMI_SLEEP_SESSION_SAMPLE
        # - XIAOMI_SLEEP_TIME_SAMPLE
        # - XIAOMI_SLEEP_STAGE_SAMPLE
        # Por ahora retornamos vacío
        return []
    
    def get_all_data(self):
        """Obtiene todos los datos principales"""
        datos = {
            "hr_actual": None,
            "hr_historial": [],
            "pasos": 0,
            "bateria": None,
            "sueno": [],
            "actividad_reciente": [],
            "timestamp_lectura": datetime.now().isoformat()
        }
        
        # Leer HR
        hr = self.get_last_hr()
        if hr:
            datos["hr_actual"] = hr
        
        # Historial HR (últimas 20 mediciones)
        datos["hr_historial"] = self.get_hr_history(20)
        
        # Pasos
        datos["pasos"] = self.get_steps_today()
        
        # Batería
        bat = self.get_battery()
        if bat:
            datos["bateria"] = bat
        
        # Sueño
        datos["sueno"] = self.get_sleep_last_night()
        
        # Actividad reciente (últimas 2 horas)
        datos["actividad_reciente"] = self.get_activity_summary(20)
        
        return datos
    
    def listar_tablas(self):
        """Lista todas las tablas disponibles (para debugging)"""
        try:
            self.c.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tablas = [row[0] for row in self.c.fetchall()]
            return tablas
        except:
            return []

def leer_datos_miband(ruta_db):
    """Función helper para leer datos rápidamente"""
    db = MiBandDB(ruta_db)
    
    if not db.conectar():
        return None
    
    datos = db.get_all_data()
    db.cerrar()
    
    return datos
