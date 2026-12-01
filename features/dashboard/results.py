import json
import os
from tempfile import NamedTemporaryFile

from django.conf import settings


def save_results(report):
    path = settings.DASHBOARD_RESULTS
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as temporary:
        temporary_path = temporary.name
        try:
            json.dump(report, temporary, indent=2)
            temporary.write("\n")
            temporary.close()
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)


def load_results():
    try:
        return json.loads(settings.DASHBOARD_RESULTS.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
