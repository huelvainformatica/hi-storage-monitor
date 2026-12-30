"""Instantánea de bloques sin abrir /dev. Los identificadores crudos no salen de aquí."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from .local import Local, attribute, describe, inventory, members
from ..model import Sample

HIDDEN_TYPES = {"c12a7328-f81f-11d2-ba4b-00a0c93ec93b", "0xef", "0x27",
                "de94bba4-06d1-4d40-a16a-bfd50179d6ac", "0x12",
                "21686148-6449-6e6f-744e-656564454649"}
INTERNAL = ("/var/lib/docker/", "/var/lib/containers/", "/run/containerd/",
            "/var/lib/kubelet/", "/run/docker/", "/run/containers/")


def metadata(path):
    return dict(line[2:].split("=", 1) for line in attribute(path).splitlines()
                if line.startswith("E:") and "=" in line)


def opaque(value):
    return sha256(value.encode(errors="surrogateescape")).hexdigest()[:32]


def backing(node):
    """Mantener la identidad de la partición al desbloquear LUKS."""
    while attribute(node / "dm/uuid").startswith("CRYPT-"):
        slaves = list((node / "slaves").glob("*"))
        if len(slaves) != 1:
            break
        node = slaves[0].resolve()
    return node


class Hardware(Local):
    def __init__(self, *, udev=Path("/run/udev/data"), **kwargs):
        super().__init__(**kwargs)
        self.udev = udev

    def read(self):
        with self.mounts.open(errors="surrogateescape") as stream:
            lines = list(stream)
            nodes, groups = inventory(lines, self.sys, include_blocks=True)
        meta = {dev: metadata(self.udev / ("b" + dev)) for dev in nodes}
        consumed = set()
        for node in nodes.values():
            if (node / "partition").exists():
                consumed.add(node.resolve().parent.name)
            consumed.update(p.name for p in (node / "slaves").glob("*"))
        rows = []

        def add(row, devices, paths):
            blocks = [nodes[d] for d in devices if d in nodes]
            disks = sorted(set().union(*(members(b) for b in blocks)))
            if not disks:
                return
            base = backing(blocks[0])
            data = meta.get(attribute(base / "dev"), {})
            disk = disks[0]
            parent = meta.get(attribute(disk / "dev"), {})
            model = (attribute(disk / "device/model") or parent.get("ID_MODEL", "")
                     ).replace("_", " ").strip()
            serial = (parent.get("ID_WWN") or parent.get("ID_SERIAL") or
                      parent.get("ID_PATH") or disk.name)
            part = attribute(base / "partition")
            identity = (data.get("ID_PART_ENTRY_UUID") or data.get("ID_FS_UUID")
                        or data.get("DM_UUID") or serial + "/" + part)
            if row.filesystem == "btrfs" and len(devices) > 1:
                identity = meta[devices[0]].get("ID_FS_UUID") or identity
            hidden = (data.get("ID_PART_ENTRY_TYPE", "").lower() in HIDDEN_TYPES or
                      data.get("ID_PART_ENTRY_NAME", "").lower() in {"recovery", "efi system partition"}
                      or row.filesystem == "swap" or bool(paths) and all(
                          p in ("/efi", "/boot/efi") or p.startswith(INTERNAL) for p, _ in paths))
            encrypted = data.get("ID_FS_TYPE") == "crypto_LUKS" or base != blocks[0]
            size = sum(int(attribute(d / "size") or 0) * 512 for d in disks)
            name = ("Sistema" if any(p == "/" for p, _ in paths) else
                    "Arranque EFI" if any(p in ("/efi", "/boot/efi") for p, _ in paths)
                    else "Unidad USB" if row.medium == "USB" else
                    f"Disco {row.medium}" + (f" · P{part}" if part else ""))
            rows.append(replace(row, key=opaque(identity), model=model[:100],
                                physical=size or None, hidden=hidden, name=name,
                                encrypted=encrypted))

        for row in self.mounted_rows(nodes, groups):
            _, devices, paths = groups[row.key]
            consumed.update(nodes[d].name for d in devices if d in nodes)
            add(row, devices, paths)
        for dev, node in nodes.items():
            if node.name.startswith(("zram", "loop")):
                size = int(attribute(node / "size") or 0) * 512
                if size:
                    mounted = any(dev in devices for _, devices, _ in groups.values())
                    rows.append(Sample(opaque(node.name), "virtual", medium="Virtual",
                                       filesystem=meta[dev].get("ID_FS_TYPE", ""),
                                       physical=size, hidden=True, name=node.name, mounted=mounted))
                continue
            if node.name in consumed:
                continue
            disks = members(node)
            if not disks:
                continue
            kind, ext, _ = describe(sorted(disks)[0])
            fs = meta[dev].get("ID_FS_TYPE", "")
            status = "locked" if fs == "crypto_LUKS" else "unmounted"
            add(Sample("", status, None, fs, kind, ext), [dev], [])
        # No medir pseudo-FS ni revelar rutas, incluso en la lista de ajustes.
        for line in lines:
            fields, tail = line.split(" - ", 1)
            fs = tail.split()[0]
            target = fields.split()[4]
            if fs == "overlay" or (fs == "tmpfs" and target in ("/tmp", "/dev/shm", "/run")):
                rows.append(Sample(opaque(fs + target), "virtual", medium="Virtual",
                                   filesystem=fs, hidden=True, mounted=True,
                                   name=f"{fs} · {len(rows) + 1}"))
        return rows
