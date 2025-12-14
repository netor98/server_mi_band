#!/bin/bash

# Script de configuración rápida para integración Mi Band 5
# Uso: ./setup_miband.sh <IP_TELEFONO> <IP_BACKEND> <ID_VIAJE>

set -e

PHONE_IP=${1:-"192.168.1.50"}
BACKEND_IP=${2:-"192.168.1.100"}
VIAJE_ID=${3:-"1"}

echo "======================================"
echo "  Configuración Mi Band → Backend"
echo "======================================"
echo ""
echo "📱 IP Teléfono: $PHONE_IP"
echo "🖥️  IP Backend:  $BACKEND_IP"
echo "🚗 ID Viaje:    $VIAJE_ID"
echo ""

# Función para hacer requests
make_request() {
    local url=$1
    local desc=$2
    echo "→ $desc..."
    if curl -s -f "$url" > /dev/null 2>&1; then
        echo "  ✅ OK"
    else
        echo "  ❌ FALLÓ"
        return 1
    fi
}

echo "1. Verificando backend..."
if curl -s -f "http://$BACKEND_IP:8000/health" > /dev/null 2>&1; then
    echo "  ✅ Backend activo en http://$BACKEND_IP:8000"
else
    echo "  ❌ Backend NO responde. Asegúrate de que esté corriendo:"
    echo "     cd /home/napo/risk-advisor-backend"
    echo "     poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000"
    exit 1
fi

echo ""
echo "2. Verificando servidor Mi Band..."
if curl -s -f "http://$PHONE_IP:5000/config" > /dev/null 2>&1; then
    echo "  ✅ Servidor Mi Band activo en http://$PHONE_IP:5000"
else
    echo "  ❌ Servidor Mi Band NO responde. Asegúrate de que esté corriendo en Termux:"
    echo "     cd /storage/emulated/0/server_mi_band"
    echo "     python servidor_gadgetbridge_oficial.py"
    exit 1
fi

echo ""
echo "3. Configurando servidor Mi Band..."
make_request "http://$PHONE_IP:5000/conectar" "Conectando Mi Band"
sleep 2

make_request "http://$PHONE_IP:5000/backend/url/$BACKEND_IP:8000" "Configurando URL backend"
sleep 1

make_request "http://$PHONE_IP:5000/backend/viaje/$VIAJE_ID" "Configurando ID viaje"
sleep 1

make_request "http://$PHONE_IP:5000/backend/activar" "Activando envío automático"
sleep 1

make_request "http://$PHONE_IP:5000/auto/sqlite/activar" "Activando lectura SQLite"
sleep 1

echo ""
echo "4. Probando conexión..."
curl -s "http://$PHONE_IP:5000/backend/test" | python3 -m json.tool

echo ""
echo "======================================"
echo "  ✅ Configuración completada"
echo "======================================"
echo ""
echo "📊 Ver datos en tiempo real:"
echo "   http://$PHONE_IP:5000/datos"
echo ""
echo "📈 Ver estadísticas de envíos:"
echo "   http://$PHONE_IP:5000/backend/estadisticas"
echo ""
echo "⚙️  Ver configuración:"
echo "   http://$PHONE_IP:5000/config"
echo ""
echo "📚 Documentación del backend:"
echo "   http://$BACKEND_IP:8000/docs"
echo ""
