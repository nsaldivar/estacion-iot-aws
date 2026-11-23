# Estación IoT Virtual con AWS IoT Core, S3, Athena, Control Remoto MQTT y CloudWatch

**Estudiante:** Nahun José Saldívar Zamora  
**ID de Cuenta AWS:** `211125679178`  
**Región:** `us-east-1` (Norte de Virginia)  
**Entorno:** AWS Academy Learner Lab + Python sobre WSL (Ubuntu)  
**Fecha:** 23 de noviembre de 2026  

---

## 1. Objetivo

Ampliar la estación IoT virtual desarrollada en Python sobre WSL para publicar telemetría continua mediante MQTT sobre TLS hacia **AWS IoT Core**, integrando el motor de reglas para:

1. Detectar lecturas de temperatura superiores a `28 °C` y generar alertas en tiempo real.
2. Almacenar automáticamente los mensajes JSON en **Amazon S3**.
3. Consultar el histórico mediante SQL sin servidores en **Amazon Athena**.
4. Recibir comandos remotos desde AWS (`set_interval` y `status`) y responder desde el dispositivo.
5. Visualizar métricas personalizadas de temperatura, humedad y alertas en **Amazon CloudWatch**.

---

## 2. Arquitectura y recursos utilizados

| Elemento | Valor configurado |
|---|---|
| Dispositivo (Thing / Client ID) | `estacion-iot-wsl` |
| Endpoint AWS IoT Core | `a1pzb5imjxrn5o-ats.iot.us-east-1.amazonaws.com` |
| Política IoT | `fer-estacion-iot-policy` (Versión activa `3`) |
| Rol IAM en reglas | `LabRole` |
| Tópico de telemetría | `estacion-iot-wsl/telemetry` |
| Tópico de alertas | `estacion-iot-wsl/alerts` |
| Tópicos de control remoto | `estacion-iot-wsl/commands` y `estacion-iot-wsl/status` |
| Bucket Amazon S3 | `estacion-iot-historico-211125679178-nahun` |
| Base de datos / Tabla Athena | `iot_telemetry_db.telemetria_estacion` |
| Espacio de nombres CloudWatch | `EstacionIoT` (`TemperaturaCelsius`, `Humedad`, `AlertasTemperatura`) |

> **Nota de seguridad:** La carpeta `certificados/` (llave privada y certificado X.509 del dispositivo) y `.venv/` se encuentran excluidos en `.gitignore`.

---

## 3. Desarrollo y evidencias

### 3.1. Prueba de continuidad y publicación continua (cada 5 s)

Tras renovar las credenciales temporales de AWS CLI (`aws sts get-caller-identity --region us-east-1`), se validó la versión inicial de `app.py` confirmando que los certificados locales mantenían la comunicación TLS con AWS IoT Core.

![Prueba de continuidad inicial](evidencias/01_prueba_continuidad.png)
*Figura 1. Prueba de continuidad inicial enviando 5 lecturas desde WSL.*

Posteriormente se modificó `app.py` para publicar de forma continua cada 5 segundos incluyendo el campo `"status"` (`"normal"` o `"alert"`) y cierre ordenado mediante `Ctrl + C`.

![Publicación continua en WSL y MQTT Test Client](evidencias/02_telemetria_continua.png)
*Figura 2. Telemetría continua desde WSL cada 5 segundos y recepción JSON en MQTT Test Client.*

---

### 3.2. Escenario 1: Detección de temperatura alta (> 28 °C) y alertas

Se creó la regla `regla_alerta_temperatura` en AWS IoT Core:

```sql
SELECT *
FROM 'estacion-iot-wsl/telemetry'
WHERE temperature_c > 28
```

Al asociar `LabRole`, Learner Lab mostró la restricción `iam:AttachRolePolicy` denegada al intentar crear una política automática, aunque la regla quedó activa y operativa gracias a los permisos preconfigurados en `LabRole`.

![Regla de alerta temperatura](evidencias/03_regla_alerta.png)
*Figura 3. Regla `regla_alerta_temperatura` activa y restricción IAM observada sobre `LabRole`.*

Al generarse la Lectura 6 (`29.4 °C`, `47.6 %`, `Estado: alert`), la regla reenvió el mensaje al tópico `estacion-iot-wsl/alerts`.

![Alerta recibida en MQTT Test Client](evidencias/04_alerta_mqtt.png)
*Figura 4. Reenvío en tiempo real hacia `estacion-iot-wsl/alerts` cuando `temperature_c > 28`.*

---

### 3.3. Escenario 2: Almacenamiento automático en Amazon S3

Se creó el bucket `estacion-iot-historico-211125679178-nahun` y la regla `regla_guardar_telemetria_s3` (`SELECT * FROM 'estacion-iot-wsl/telemetry'`) guardando cada mensaje bajo la clave dinámica `telemetry/${timestamp()}.json`.

![Regla S3 creada](evidencias/05_regla_s3.png)
*Figura 5. Regla `regla_guardar_telemetria_s3` en estado Activo.*

Al mantener el generador en ejecución se almacenaron automáticamente 24 objetos `.json` independientes en el prefijo `telemetry/`.

![Objetos JSON en S3](evidencias/06_objetos_s3.png)
*Figura 6. Persistencia automática de lecturas JSON en Amazon S3.*

---

### 3.4. Escenario 3: Consultas históricas con Amazon Athena

En **Amazon Athena** se configuró `s3://estacion-iot-historico-211125679178-nahun/athena-results/` como ubicación de resultados, se creó la base de datos `iot_telemetry_db` y la tabla externa `telemetria_estacion` con `JsonSerDe`.

```sql
SELECT *
FROM iot_telemetry_db.telemetria_estacion
LIMIT 10;
```

![Athena LIMIT 10](evidencias/07_athena_tabla_limit10.png)
*Figura 7. Validación de la tabla externa `telemetria_estacion` y consulta de registros.*

Con la consulta agregada por dispositivo se analizaron **28 lecturas**, obteniendo un promedio de **24.77 °C**, mínima de **20.7 °C** y máxima de **29.9 °C** (`4.44 KB` analizados en `677 ms`).

![Athena estadísticas](evidencias/08_athena_estadisticas.png)
*Figura 8. Consulta analítica (`COUNT`, `AVG`, `MIN`, `MAX`) en Amazon Athena.*

Con `WHERE temperature_c > 28 ORDER BY event_timestamp DESC` se recuperaron **5 registros históricos de alerta**.

![Athena alertas > 28](evidencias/09_athena_alertas.png)
*Figura 9. Filtrado histórico de temperaturas superiores a 28 °C en Athena.*

---

### 3.5. Escenario 4: Control remoto bidireccional mediante MQTT

Se amplió la política `fer-estacion-iot-policy` a la **Versión activa 3** agregando permisos `iot:Subscribe` y `iot:Receive` para `estacion-iot-wsl/commands`, e `iot:Publish` para `estacion-iot-wsl/status`.

![Política IoT Versión 3](evidencias/10_politica_iot_v3.png)
*Figura 10. Política `fer-estacion-iot-policy` actualizada con permisos de comandos y respuestas.*

Tras actualizar `app.py` con cola de mensajes (`queue.Queue`), se enviaron los comandos `{"command": "set_interval", "seconds": 10}` y `{"command": "status"}` desde MQTT Test Client, cambiando dinámicamente el intervalo de 5 s a 10 s y respondiendo en `estacion-iot-wsl/status`.

![Comandos remotos en WSL](evidencias/11_comandos_mqtt_wsl.png)
*Figura 11. Recepción de comandos `set_interval` y `status` en WSL con ajuste dinámico a 10 segundos.*

---

### 3.6. Escenario 5: Métricas y visualización en Amazon CloudWatch

Se crearon las reglas `regla_metricas_temperatura`, `regla_metricas_humedad` y `regla_metricas_alertas` enviando datos al espacio de nombres personalizado `EstacionIoT`.

![Reglas IoT hacia CloudWatch](evidencias/12_reglas_cloudwatch.png)
*Figura 12. Reglas de enrutamiento activas en AWS IoT Core hacia S3, alertas y CloudWatch.*

En `DashboardEstacionIoT` (periodo de 1 minuto) se visualizaron las series de `TemperaturaCelsius`, `Humedad` y `AlertasTemperatura`.

![Dashboard CloudWatch](evidencias/13_dashboard_cloudwatch.png)
*Figura 13. Visualización de las tres métricas personalizadas en Amazon CloudWatch.*

---

## 4. Conclusión y restricciones en AWS Learner Lab

### Uso de los servicios
La integración demostró cómo **AWS IoT Core** permite centralizar la ingesta segura por MQTT/TLS y desacoplar el procesamiento mediante reglas hacia múltiples servicios sin modificar la lógica de captura del sensor por cada destino: **Amazon S3** aporta almacenamiento duradero en JSON, **Amazon Athena** habilita análisis SQL serverless sobre el histórico, **Amazon CloudWatch** ofrece observabilidad en tiempo real mediante métricas y umbrales, y la mensajería bidireccional MQTT permite gobernar parámetros operativos de forma remota.

### Restricciones observadas en AWS Learner Lab
1. **Credenciales temporales de AWS CLI:** las llaves de sesión bajo `voclabs` caducan entre sesiones (`InvalidClientTokenId`) y deben renovarse manualmente en `~/.aws/credentials`, a diferencia de los certificados X.509 del dispositivo que persisten.
2. **Restricciones IAM sobre `LabRole`:** no se permite crear nuevos roles ni ejecutar `iam:AttachRolePolicy` sobre `LabRole`; aunque la consola muestra una advertencia roja al crear reglas, estas quedan activas y operan con los permisos preasignados al rol.
3. **Límites del entorno sandbox:** el laboratorio requiere activación manual (*Start Lab*), está limitado a `us-east-1` y restringe la edición de políticas protegidas.