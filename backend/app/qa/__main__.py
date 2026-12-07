"""Тесттерді консольден іске қосу: python -m app.qa all"""

import argparse
import io
import sys
import threading

from app.qa.runner import execute
from app.qa.tasks import TASKS

if isinstance(sys.stdout, io.TextIOWrapper):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows консолінде cp1251 қазақ әріптерін білмейді

parser = argparse.ArgumentParser(prog="python -m app.qa")
parser.add_argument("task", choices=TASKS)
result = execute(parser.parse_args().task, lambda line: print(line, flush=True), threading.Event())
print(f"\n{result['title']}: {result['status']}, {result['seconds']} сек")
sys.exit(0 if result["status"] == "passed" else 1)
