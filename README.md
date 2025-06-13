# LAN File Share

Transfer files between devices on the same local network - no internet, no cloud, no accounts.

## Features

- **Zero-config discovery** - devices running LAN Share automatically find each other via UDP broadcast
- **Browser-based UI** - no app to install on receiving devices; any browser works
- **Drag & drop upload** - share files instantly by dropping them into the browser
- **Cross-platform** - runs on Windows, macOS, and Linux
- **Large file support** - handles files up to 10 GB
- **No internet required** - everything stays on your local network

## Requirements

- Python 3.10+
- pip

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```bash
python app.py
```

Then open **http://localhost:5000** in any browser.

Other devices on the same Wi-Fi or LAN can connect to your machine's local IP address shown in the terminal - for example `http://192.168.1.42:5000`.

### Sharing files

1. Open the app in your browser
2. Drag files onto the upload zone, or click to browse
3. Uploaded files appear in the grid and are immediately visible to other LAN Share users

### Receiving files

1. When other devices running LAN Share are detected they appear in the left sidebar
2. Click a device to browse its shared files
3. Click **Download** to save any file to your machine

### Options

| Environment variable | Default        | Description              |
|----------------------|----------------|--------------------------|
| `PORT`               | `5000`         | Web server port          |
| `DEVICE_NAME`        | hostname       | Display name for device  |

```bash
PORT=8080 DEVICE_NAME="Living Room PC" python app.py
```

## Firewall

On Windows you may be prompted to allow Python through the firewall when the app starts. Allow access on **Private networks** to enable peer discovery and cross-device transfers.

## How it works

| Component      | Technology                        |
|----------------|-----------------------------------|
| Discovery      | UDP broadcast on port 55432       |
| Web server     | Flask (Python)                    |
| File transfer  | HTTP - streamed through Flask     |
| UI             | Vanilla JS, no frameworks         |

## License

MIT
