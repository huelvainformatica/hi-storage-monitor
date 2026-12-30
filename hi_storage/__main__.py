import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
import signal
import time

from .model import Monitor
from .providers.local import Local
from .providers.hardware import Hardware


def main():
    parser = argparse.ArgumentParser(description="HI Storage Monitor · almacenamiento local")
    parser.add_argument("--watch", action="store_true", help="repetir hasta Ctrl+C")
    parser.add_argument("--interval", type=int, default=60, help="segundos entre lecturas")
    parser.add_argument("--hardware", action="store_true", help="incluir unidades sin montar y filtrar internas")
    args = parser.parse_args()
    if args.interval < 1:
        parser.error("El intervalo debe ser positivo")
    monitor = Monitor(Hardware(interval=args.interval) if args.hardware else Local(args.interval))
    while True:
        try:
            samples = monitor.refresh()
        except OSError:
            print('{"error":"inventario_no_disponible"}', flush=True)
            if not args.watch:
                return 1
        else:
            now = datetime.now(timezone.utc)
            rows = []
            for sample in samples:
                if args.hardware and sample.hidden:
                    continue
                usage = sample.usage
                rows.append(dict(key=sample.key, status=sample.status,
                                 medium=sample.medium, external=sample.external,
                                 physical=sample.physical, mounted=sample.mounted,
                                 usage=asdict(usage) if usage else None,
                                 percent=usage.percent if usage else None,
                                 color=sample.color(), stale=sample.stale(now, args.interval),
                                 last_success=sample.last_success))
            print(json.dumps(rows, default=str), flush=True)
            if not args.watch:
                return int(any(s.status == "error" for s in samples))
        time.sleep(args.interval)


if __name__ == "__main__":
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
