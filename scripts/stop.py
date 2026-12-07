"""Осы жобаның 8000 және 5173 порттарындағы серверлерін ғана тоқтатады."""

from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
stopped = 0
for connection in psutil.net_connections("tcp"):
    if connection.status != psutil.CONN_LISTEN or connection.laddr.port not in (8000, 5173):
        continue
    if not connection.pid:
        continue
    try:
        process = psutil.Process(connection.pid)
        if Path(process.cwd()).is_relative_to(ROOT):
            # Интерфейстен басталған тест процестері де бірге тоқтайды.
            for child in process.children(recursive=True):
                child.kill()
            process.terminate()
            stopped += 1
            print(f"Порт {connection.laddr.port}: тоқтатылды")
        else:
            print(f"Порт {connection.laddr.port}: басқа бағдарламаға тиесілі, тиіспедік")
    except psutil.Error as error:
        print(f"Порт {connection.laddr.port}: {error}")
if not stopped:
    print("Іске қосылған сервер табылмады.")
