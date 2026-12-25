import argparse

import uvicorn

p = argparse.ArgumentParser(prog="python -m ezview")
p.add_argument("--red", action="store_true", help="acepta conexiones de otros equipos, necesario para la pulsera real")
p.add_argument("--puerto", type=int, default=8000)
args = p.parse_args()
uvicorn.run("ezview.api:app", host="0.0.0.0" if args.red else "127.0.0.1", port=args.puerto)
