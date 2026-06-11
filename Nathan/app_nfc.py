from flask import Flask, jsonify, render_template, request, Response
from flask_cors import CORS
import hashlib
import base64
import json
import threading
import paho.mqtt.client as mqtt
import time
from datetime import datetime

app = Flask(__name__, template_folder='.', static_folder='.')
CORS(app) # Débloque la sécurité du navigateur automatiquement

donnees = {
    "rssi": -79, "snr": 7.8, "payload_hex": "4e6a2681bd0415699022",
    "timestamp": "--:--:--", "entropie": "En attente...", "batterie": 100.0
}

ecouteurs_nfc = []

def notifier_evenement_nfc():
    global ecouteurs_nfc
    for queue in ecouteurs_nfc:
        queue.append("update")

# ========== MQTT ==========
THE_THINGS_SERVER = "eu1.cloud.thethings.network"
APPLICATION_ID = "rt-ttn-app"
API_KEY = "NNSXS.Y2EZEW4C5NPULIO765GW7XXNL5XPP4K3FELUSRA.ALLDR5IUAJKXWQ2XLU4JG6PVGJVJG2L3UPJFL7ZJSNLL6HOOTN2A"

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        client.subscribe(f"v3/{APPLICATION_ID}@ttn/devices/nfc-reader-04/up")

def on_message(client, userdata, msg):
    global donnees
    try:
        data = json.loads(msg.payload.decode('utf-8'))
        uplink = data.get("uplink_message", {})
        payload_b64 = uplink.get("frm_payload", "")
        rssi = uplink.get("rx_metadata", [{}])[0].get("rssi", 0)
        snr = uplink.get("rx_metadata", [{}])[0].get("snr", 0)
        batterie = uplink.get("last_battery_percentage", {}).get("value", 0)

        time_str = datetime.now().strftime('%H:%M:%S')

        if payload_b64:
            raw_bytes = base64.b64decode(payload_b64)
            payload_hex = raw_bytes.hex()
            
            donnees.update({
                "rssi": rssi, "snr": snr, "payload_hex": payload_hex,
                "timestamp": time_str, "batterie": batterie
            })
            notifier_evenement_nfc()

    except Exception as e:
        print(f"[ERREUR NFC] : {e}")

def start_mqtt():
    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(f"{APPLICATION_ID}@ttn", API_KEY)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(THE_THINGS_SERVER, 1883, 60)
    client.loop_forever()

# ========== ROUTES ==========
@app.route('/')
def index():
    return render_template('nfc.html')

@app.route('/api/data')
def get_data():
    chaine_nfc = f"{donnees['rssi']}{donnees['snr']}{donnees['timestamp']}"
    donnees["entropie"] = hashlib.sha256(chaine_nfc.encode()).hexdigest()
    return jsonify(donnees)

@app.route('/api/stream')
def stream_nfc():
    def listen():
        my_queue = []
        ecouteurs_nfc.append(my_queue)
        try:
            while True:
                if my_queue:
                    my_queue.pop(0)
                    yield "data: rfid_trigger\n\n"
                time.sleep(0.2)
        except GeneratorExit:
            ecouteurs_nfc.remove(my_queue)
    return Response(listen(), mimetype='text/event-stream')

@app.route('/api/entropy')
def get_entropy():
    with open('/proc/sys/kernel/random/entropy_avail', 'r') as f:
        return f.read().strip() + "\n"

if __name__ == '__main__':
    t = threading.Thread(target=start_mqtt, daemon=True)
    t.start()
    app.run(host='0.0.0.0', port=5001, debug=False)
