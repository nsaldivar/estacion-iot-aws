import json
import random
import threading
from datetime import datetime, timezone
from pathlib import Path

from awscrt import mqtt
from awsiot import mqtt_connection_builder

ENDPOINT = "a1pzb5imjxrn5o-ats.iot.us-east-1.amazonaws.com"
CLIENT_ID = "estacion-iot-wsl"
TOPIC_TELEMETRY = "estacion-iot-wsl/telemetry"
TOPIC_COMMANDS = "estacion-iot-wsl/commands"
TOPIC_RESPONSES = "estacion-iot-wsl/responses"

CERT_DIR = Path(__file__).resolve().parent / "certificados"
CERTIFICATE = CERT_DIR / "device.pem.crt"
PRIVATE_KEY = CERT_DIR / "private.pem.key"
ROOT_CA = CERT_DIR / "AmazonRootCA1.pem"

state = {"interval": 5, "paused": False, "sequence": 0}
lock = threading.Lock()
stop_event = threading.Event()
connection = None


def ahora():
    return datetime.now(timezone.utc).isoformat()


def responder(comando, resultado, detalle=""):
    with lock:
        estado = dict(state)
    mensaje = {
        "device_id": CLIENT_ID,
        "command": comando,
        "result": resultado,
        "detail": detalle,
        "state": estado,
        "timestamp": ahora(),
    }
    connection.publish(
        topic=TOPIC_RESPONSES,
        payload=json.dumps(mensaje),
        qos=mqtt.QoS.AT_LEAST_ONCE,
    )
    print(f"Respuesta enviada: {comando} -> {resultado}")


def on_command(topic, payload, dup, qos, retain, **kwargs):
    try:
        cmd = json.loads(payload)
        accion = cmd.get("action")
    except Exception:
        responder("desconocido", "error", "El mensaje no es un JSON válido")
        return

    print(f"Comando recibido: {accion}")

    if accion == "set_interval":
        segundos = cmd.get("seconds")
        if isinstance(segundos, (int, float)) and 1 <= segundos <= 60:
            with lock:
                state["interval"] = segundos
            responder(accion, "ok", f"Intervalo cambiado a {segundos} s")
        else:
            responder(accion, "error", "seconds debe ser un número entre 1 y 60")
    elif accion == "pause":
        with lock:
            state["paused"] = True
        responder(accion, "ok", "Simulación en pausa")
    elif accion == "resume":
        with lock:
            state["paused"] = False
        responder(accion, "ok", "Simulación reanudada")
    elif accion == "status":
        responder(accion, "ok", "Estado actual")
    elif accion == "stop":
        responder(accion, "ok", "Dispositivo deteniéndose")
        stop_event.set()
    else:
        responder(str(accion), "error", "Comando no soportado")


def publicar_lectura():
    with lock:
        state["sequence"] += 1
        numero = state["sequence"]
    temperatura = round(random.uniform(20, 30), 1)
    humedad = round(random.uniform(40, 80), 1)
    mensaje = {
        "device_id": CLIENT_ID,
        "sequence": numero,
        "temperature_c": temperatura,
        "humidity_pct": humedad,
        "status": "normal",
        "timestamp": ahora(),
    }
    connection.publish(
        topic=TOPIC_TELEMETRY,
        payload=json.dumps(mensaje),
        qos=mqtt.QoS.AT_LEAST_ONCE,
    )
    print(f"Lectura {numero}: {temperatura} °C, {humedad} %")


def main():
    global connection
    connection = mqtt_connection_builder.mtls_from_path(
        endpoint=ENDPOINT,
        cert_filepath=str(CERTIFICATE),
        pri_key_filepath=str(PRIVATE_KEY),
        ca_filepath=str(ROOT_CA),
        client_id=CLIENT_ID,
        clean_session=True,
        keep_alive_secs=30,
    )

    conectado = False
    try:
        print("Conectando con AWS IoT Core...")
        connection.connect().result(timeout=15)
        conectado = True
        print("Dispositivo conectado.")

        future, _ = connection.subscribe(
            topic=TOPIC_COMMANDS,
            qos=mqtt.QoS.AT_LEAST_ONCE,
            callback=on_command,
        )
        future.result(timeout=10)
        print(f"Escuchando comandos en {TOPIC_COMMANDS}")
        print("Ctrl+C para detener.\n")

        while not stop_event.is_set():
            with lock:
                pausado = state["paused"]
                intervalo = state["interval"]
            if pausado:
                stop_event.wait(0.5)
            else:
                publicar_lectura()
                stop_event.wait(intervalo)

    except KeyboardInterrupt:
        print("\nDetenido por el usuario.")
    except Exception as error:
        print("Error de comunicación:", error)
    finally:
        if conectado:
            connection.disconnect().result(timeout=10)
            print("Dispositivo desconectado.")


if __name__ == "__main__":
    main()
