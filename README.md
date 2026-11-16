# Estación IoT virtual con AWS IoT Core

Simulación de una estación de sensores (temperatura y humedad) en Python/WSL que publica por MQTT sobre TLS a AWS IoT Core.

## Contenido
- `app.py`: dispositivo virtual (publica 5 lecturas).
- `regla-s3.json`: regla IoT que guarda la telemetría en S3.
- `requirements.txt`: dependencias (awsiotsdk).

## Escenarios completados
1. Telemetría a `estacion-iot-wsl/telemetry`.
2. Alertas con IoT Rules (temperatura alta) en `estacion-iot-wsl/alerts`.
3. Almacenamiento de lecturas en Amazon S3.

## Pendientes
Análisis con Athena y control remoto por MQTT.

## Seguridad
La carpeta `certificados/` (certificado X.509 y clave privada) no se versiona.
