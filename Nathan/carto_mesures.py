import paho.mqtt.client as mqtt
import json
import base64
import csv
import os
import sys
from datetime import datetime

THE_THINGS_SERVER = "eu1.cloud.thethings.network"
APPLICATION_ID = "rt-ttn-app"
API_KEY = "NNSXS.Y2EZEW4C5NPULIO765GW7XXNL5XPP4K3FELUSRA.ALLDR5IUAJKXWQ2XLU4JG6PVGJVJG2L3UPJFL7ZJSNLL6HOOTN2A"

FICHIER_CSV = "/var/www/html/carto/mesures.csv"
os.makedirs("/var/www/html/carto", exist_ok=True)

coords_actuelles = {"lat": None, "lon": None, "nom": ""}

def saisir_coordonnees():
    coords_actuelles["nom"] = input("Nom du point (ex: jardin_nord) : ").strip()
    raw = input("Coordonnees (ex: 43.3468788, 3.2220988) : ").strip()
    raw = raw.replace("(", "").replace(")", "").replace('"', "").replace("'", "")
    lat, lon = raw.split(",")
    coords_actuelles["lat"] = float(lat.strip())
    coords_actuelles["lon"] = float(lon.strip())
    print(f"[OK] {coords_actuelles['nom']} ({coords_actuelles['lat']}, {coords_actuelles['lon']})")

def sauvegarder(rssi, payload_hex):
    existe = os.path.exists(FICHIER_CSV)
    with open(FICHIER_CSV, "a", newline="") as f:
        writer = csv.writer(f)
        if not existe:
            writer.writerow(["timestamp", "nom", "latitude", "longitude", "rssi", "payload_hex"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            coords_actuelles["nom"],
            coords_actuelles["lat"],
            coords_actuelles["lon"],
            rssi,
            payload_hex
        ])
    print(f"[CSV] {coords_actuelles['nom']} | RSSI:{rssi} dBm")

def on_connect(client, userdata, flags, rc, properties=None):
    print(f"[RESEAU] Connecte au broker TTN (Code : {rc})")
    if rc == 0:
        topic = f"v3/{APPLICATION_ID}@ttn/devices/nfc-reader-04/up"
        client.subscribe(topic)
        print(f"[MQTT] Abonne : {topic}")
        print(">>> Passe le badge NFC pour commencer <<<\n")

def on_message(client, userdata, msg):
    try:
        donnees = json.loads(msg.payload.decode("utf-8"))
        uplink = donnees.get("uplink_message", {})
        payload_b64 = uplink.get("frm_payload", "")
        rssi = uplink.get("rx_metadata", [{}])[0].get("rssi", 0)

        payload_hex = ""
        if payload_b64:
            payload_hex = base64.b64decode(payload_b64).hex()

        print(f"\n[TRAME] RSSI:{rssi} dBm | HEX:{payload_hex}")

        saisir_coordonnees()
        sauvegarder(rssi, payload_hex)

        stop = input("Arreter la collecte ? (o/n) : ").strip().lower()
        if stop == "o":
            print("[FIN] Collecte terminee.")
            sys.exit(0)

        rep = input("Meme position ? (o/n) : ").strip().lower()
        if rep == "o":
            print(">>> Passe le badge pour une nouvelle mesure au meme endroit <<<")
        else:
            print(">>> Deplace toi et passe le badge au nouveau point <<<\n")

    except Exception as e:
        print(f"[ERREUR] : {e}")

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set(f"{APPLICATION_ID}@ttn", API_KEY)
client.on_connect = on_connect
client.on_message = on_message

print("[RESEAU] Connexion TTN...")
client.connect(THE_THINGS_SERVER, 1883, 60)
client.loop_forever()
