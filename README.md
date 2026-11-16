# Estación IoT virtual con AWS IoT Core

Simulación de una estación de sensores (temperatura y humedad) en Python/WSL que publica por MQTT sobre TLS a AWS IoT Core.

## Contenido
- `app.py`: dispositivo virtual (publica 5 lecturas).
- `app_comandos.py`: dispositivo persistente que recibe comandos por MQTT y responde.
- `regla-s3.json`: regla IoT que guarda la telemetría en S3.
- `policy-v2.json`: política IoT ampliada (suscripción y recepción de comandos).
- `requirements.txt`: dependencias (awsiotsdk).

## Escenarios completados
1. Telemetría a `estacion-iot-wsl/telemetry`.
2. Alertas con IoT Rules (temperatura alta) en `estacion-iot-wsl/alerts`.
3. Almacenamiento de lecturas en Amazon S3.
4. Análisis con Amazon Athena (tabla con partition projection sobre S3).
5. Control remoto por MQTT: comandos en `estacion-iot-wsl/commands`, respuestas en `estacion-iot-wsl/responses` (status, set_interval, pause, resume, stop).

## Seguridad
La carpeta `certificados/` (certificado X.509 y clave privada) no se versiona.
