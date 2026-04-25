# Quickstart

## Windows

```powershell
git clone https://github.com/2300381391-del/shale-fracture-simulator.git
cd shale-fracture-simulator
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

Open `http://127.0.0.1:5174`.

Run a batch simulation:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\simulate.ps1
```

Run calibration:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\calibrate.ps1
```

## macOS/Linux

```bash
git clone https://github.com/2300381391-del/shale-fracture-simulator.git
cd shale-fracture-simulator
chmod +x scripts/*.sh
./scripts/setup.sh
./scripts/start.sh
```

Open `http://127.0.0.1:5174`.

## Docker

```bash
docker compose up --build
```

Open `http://127.0.0.1:8000`.
