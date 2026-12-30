"""Storage Box en Hetzner Console. Todas las consultas son GET."""
from ..model import Sample, Usage
from .transport import Failure, request


def from_bytes(capacity, occupied):
    if type(capacity) is not int or capacity <= 0 or type(occupied) is not int:
        raise ValueError("Cuota inválida")
    return Usage(capacity, occupied, max(0, capacity - occupied))


class Hetzner:
    interval = 600

    def read(self):
        return [Sample("hetzner", "sin_configurar")]



BASE = "https://api.hetzner.com/v1/storage_boxes"


def boxes(token, cancel):
    result = {}
    page = 1
    while page <= 100:
        data = request(f"{BASE}?page={page}", cancel, bearer=token)
        items = data.get("storage_boxes")
        if not isinstance(items, list):
            raise Failure("incomplete")
        for item in items:
            if not isinstance(item, dict) or type(item.get("id")) is not int:
                raise Failure("incomplete")
            result[item["id"]] = f'{item.get("name") or "Storage Box"} · {item["id"]}'
        following = (data.get("meta") or {}).get("pagination", {}).get("next_page")
        if not following:
            break
        if following != page + 1:
            raise Failure("incomplete")
        page += 1
    if not result:
        raise Failure("missing")
    return result


def quota(auth, cancel):
    if type(auth.get("box")) is not int:
        raise Failure("missing")
    data = request(f'{BASE}/{auth["box"]}', cancel, bearer=auth["token"])
    try:
        box = data["storage_box"]
        if box.get("status") == "initializing":
            raise Failure("pending")
        if box.get("status") in ("locked", "deleting", "deleted"):
            raise Failure("denied")
        return from_bytes(box["storage_box_type"]["size"], box["stats"]["size"])
    except (TypeError, KeyError, ValueError, AttributeError):
        raise Failure("incomplete") from None
