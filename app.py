import json
import queue
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from awsiot import mqtt_connection_builder
from awscrt import mqtt

# Configuración del dispositivo
ENDPOINT = "a1pzb5imjxrn5o-ats.iot.us-east-1.amazonaws.com"
CLIENT_ID = "estacion-iot-wsl"

TELEMETRY_TOPIC = "estacion-iot-wsl/telemetry"
COMMAND_TOPIC = "estacion-iot-wsl/commands"
STATUS_TOPIC = "estacion-iot-wsl/status"

INITIAL_INTERVAL_SECONDS = 5
MIN_INTERVAL_SECONDS = 1
MAX_INTERVAL_SECONDS = 60

# Ubicación de los certificados
BASE_DIR = Path(__file__).resolve().parent
CERT_DIR = BASE_DIR / "certificados"

CERTIFICATE = CERT_DIR / "device.pem.crt"
PRIVATE_KEY = CERT_DIR / "private.pem.key"
ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"


def publish_json(connection, topic, message):
    """Publica un mensaje JSON y espera su confirmación."""
    future, _ = connection.publish(
        topic=topic,
        payload=json.dumps(message),
        qos=mqtt.QoS.AT_LEAST_ONCE
    )
    future.result(timeout=10)


def process_command(payload, connection, interval_seconds):
    """Procesa un comando recibido y devuelve el intervalo vigente."""

    try:
        command_data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        print("\nComando ignorado: el contenido no es JSON válido.")
        return interval_seconds, False

    if not isinstance(command_data, dict):
        print("\nComando ignorado: se esperaba un objeto JSON.")
        return interval_seconds, False

    command = command_data.get("command")
    interval_changed = False

    if command == "set_interval":
        seconds = command_data.get("seconds")

        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, int)
            or not MIN_INTERVAL_SECONDS <= seconds <= MAX_INTERVAL_SECONDS
        ):
            result = "error"
            message = (
                f"El intervalo debe ser un entero entre "
                f"{MIN_INTERVAL_SECONDS} y {MAX_INTERVAL_SECONDS}."
            )
        else:
            interval_changed = seconds != interval_seconds
            interval_seconds = seconds
            result = "updated"
            message = f"Intervalo actualizado a {interval_seconds} segundos."

    elif command == "status":
        result = "ok"
        message = "Estado actual del dispositivo."

    else:
        result = "error"
        message = "Comando no reconocido. Use set_interval o status."

    response = {
        "device_id": CLIENT_ID,
        "command": command if isinstance(command, str) else "unknown",
        "result": result,
        "interval_seconds": interval_seconds,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    try:
        publish_json(connection, STATUS_TOPIC, response)
        print(f"\nComando recibido: {command}")
        print(f"Respuesta publicada en {STATUS_TOPIC}: {message}")
    except Exception as error:
        print(f"\nNo se pudo publicar la respuesta: {error}")

    return interval_seconds, interval_changed


def main():
    command_queue = queue.Queue()
    connection = mqtt_connection_builder.mtls_from_path(
        endpoint=ENDPOINT,
        cert_filepath=str(CERTIFICATE),
        pri_key_filepath=str(PRIVATE_KEY),
        ca_filepath=str(ROOT_CA),
        client_id=CLIENT_ID,
        clean_session=True,
        keep_alive_secs=30
    )

    conectado = False
    numero = 0
    interval_seconds = INITIAL_INTERVAL_SECONDS

    def on_command_received(topic, payload, **kwargs):
        command_queue.put(payload)

    try:
        print("Conectando con AWS IoT Core...")
        connection.connect().result(timeout=15)
        conectado = True

        print("Dispositivo conectado correctamente.")

        subscribe_future, _ = connection.subscribe(
            topic=COMMAND_TOPIC,
            qos=mqtt.QoS.AT_LEAST_ONCE,
            callback=on_command_received
        )
        subscribe_future.result(timeout=10)

        print(f"Suscripción confirmada: {COMMAND_TOPIC}")
        print(f"Publicando telemetría cada {interval_seconds} segundos.")
        print("Esperando comandos de AWS.")
        print("Para detener el dispositivo, pulsa Ctrl + C.\n")

        next_publish = time.monotonic()

        while True:
            timeout = max(0, next_publish - time.monotonic())

            try:
                payload = command_queue.get(timeout=timeout)

                interval_seconds, changed = process_command(
                    payload,
                    connection,
                    interval_seconds
                )

                if changed:
                    next_publish = time.monotonic() + interval_seconds

            except queue.Empty:
                numero += 1
                temperatura = round(random.uniform(20, 30), 1)
                humedad = round(random.uniform(40, 80), 1)
                estado = "alert" if temperatura > 28 else "normal"

                mensaje = {
                    "device_id": CLIENT_ID,
                    "sequence": numero,
                    "temperature_c": temperatura,
                    "humidity_pct": humedad,
                    "status": estado,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }

                publish_json(connection, TELEMETRY_TOPIC, mensaje)

                print(
                    f"Lectura {numero} | "
                    f"Temperatura: {temperatura} °C | "
                    f"Humedad: {humedad} % | "
                    f"Estado: {estado} | "
                    f"Intervalo: {interval_seconds} s"
                )

                next_publish = time.monotonic() + interval_seconds

    except KeyboardInterrupt:
        print("\nDetención solicitada por el usuario.")

    except Exception as error:
        print("Error de comunicación:", error)

    finally:
        if conectado:
            try:
                connection.disconnect().result(timeout=10)
                print("Dispositivo desconectado.")
            except Exception as error:
                print("No se pudo completar la desconexión:", error)


if __name__ == "__main__":
    main()
