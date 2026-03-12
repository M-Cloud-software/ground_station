# Ground Station Server

`ground_station_server.py` is a standalone Python script that runs on your laptop and receives detection data transmitted from the Jetson over the cellular (LTE) link.

No ROS2 installation required. Standard Python 3.8+ only.

---

## How It Works

When the drone detects a tarp, the `jetson_modem_node` on the Jetson sends an HTTP POST to this server containing two things:

- The annotated image (JPEG) with bounding boxes drawn over detected tarps
- A JSON payload with the drone's GPS position and the projected GPS coordinates of each detected tarp

The server receives the POST, prints a summary to the terminal, and saves both the image and JSON to disk.

Nothing is sent if a frame has no detections — you only receive data when something is actually found.

---

## Setup

No dependencies beyond the Python standard library. Just run it:

```bash
python3 ground_station_server.py
```

Default behaviour: listens on port `8080`, saves files to `./detections/`.

### Options

```bash
python3 ground_station_server.py --port 8080 --save-dir ./detections
```

| Argument | Default | Description |
|---|---|---|
| `--port` | `8080` | Port to listen on |
| `--host` | `0.0.0.0` | Network interface to bind (0.0.0.0 = all) |
| `--save-dir` | `./detections` | Folder where images and JSON are saved |

---

## Configuring the Jetson to Point at Your Laptop

You need your laptop's IP address on the network the Jetson will reach you on.

```bash
ip addr      # Linux / macOS
ipconfig     # Windows
```

Then set it in `jetson_modem/config/modem_params.yaml`:

```yaml
jetson_modem:
  ros__parameters:
    server_ip: "192.168.1.100"   # ← your laptop's IP here
    server_port: 8080
```

Rebuild the package after changing the config:

```bash
cd ~/ws_air_asset
colcon build --packages-select jetson_modem
```

Or pass it directly at launch without editing the file:

```bash
ros2 launch jetson_modem modem.launch.py server_ip:=192.168.1.100
```

---

## Terminal Output

Each detection event prints a block like this:

```
[2026-03-11 14:32:01]  1 detection(s)
  Drone position : lat=37.774900  lon=-122.419400  alt=30.0m
  [0] tarp  pixels=3072  target → lat=37.774821  lon=-122.419187
  Image saved    : ./detections/20260311_143201_123456.jpg
```

---

## Saved Files

Each detection event produces two files in `--save-dir`, named by timestamp:

```
detections/
├── 20260311_143201_123456.jpg    ← annotated image with bounding boxes
└── 20260311_143201_123456.json   ← full JSON payload
```

The JSON contains:

```json
{
  "drone_lat": 37.7749,
  "drone_lon": -122.4194,
  "drone_alt": 30.0,
  "detections": [
    {
      "label": "tarp",
      "bbox": [192, 160, 320, 240],
      "pixel_center": [256, 200],
      "pixel_count": 3072,
      "target_lat": 37.774821,
      "target_lon": -122.419187
    }
  ]
}
```

---

## Troubleshooting

**Nothing is being received**
- Confirm the server is running and the port is correct
- Check the Jetson can reach your laptop: `ping <laptop_ip>` from the Jetson
- Make sure your laptop's firewall isn't blocking the port
- Verify `server_ip` in `modem_params.yaml` matches your laptop's actual IP

**"Connection refused" in the Jetson logs**
- The server isn't running, or is on a different port than configured

**Images are blank or missing bounding boxes**
- The image is sent correctly but detection didn't trigger — check that `tarp_detection_node` is running and publishing to `/detection_image`
