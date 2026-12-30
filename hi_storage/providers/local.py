"""Inventario Linux con mountinfo, sysfs y una consulta por sistema de archivos."""
import os
from pathlib import Path
import re

from ..model import Sample, Usage

FILESYSTEMS = frozenset("btrfs ext2 ext3 ext4 xfs f2fs vfat exfat ntfs ntfs3 "
                        "bcachefs jfs reiserfs hfsplus".split())


def unescape(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)


def attribute(path):
    try:
        return path.read_text(errors="surrogateescape").strip()
    except OSError:
        return ""


def members(node):
    """Resolver particiones, cifrado, RAID y LVM hasta sus discos físicos."""
    if (node / "partition").exists():
        node = node.resolve().parent
    slaves = list((node / "slaves").glob("*"))
    if slaves:
        return set().union(*(members(s) for s in slaves))
    if not (node / "device").exists() or node.name.startswith(
            ("loop", "ram", "zram", "nbd", "sr", "rbd", "fd", "zd")):
        return set()
    return {node.resolve()}


def describe(disk):
    rotational = attribute(disk / "queue/rotational")
    kind = ("NVMe" if disk.name.startswith("nvme") else
            {"0": "SSD", "1": "HDD"}.get(rotational, "desconocido"))
    usb = any(re.fullmatch(r"usb\d+", part) for part in disk.parts)
    removable = attribute(disk / "removable") == "1"
    if usb and removable:
        kind = "USB"  # Las memorias flash también pueden indicar ROTA=1.
    asleep = attribute(disk / "device/power/runtime_status") in {
        "suspended", "suspending"}
    return kind, usb or removable, asleep


def inventory(lines, sys=Path("/sys"), *, include_blocks=False):
    nodes = {}
    aliases = {}
    for node in (sys / "class/block").iterdir():
        dev = attribute(node / "dev")
        nodes[dev] = node
        aliases["/dev/" + node.name] = dev
        name = attribute(node / "dm/name")
        if name:
            aliases["/dev/mapper/" + name] = dev

    pools = {}
    for folder in (sys / "fs/btrfs").glob("*/devices"):
        devices = sorted(filter(None, (attribute(p) for p in folder.glob("*/dev"))))
        for dev in devices:
            pools[dev] = devices

    groups = {}
    for line in lines:
        left, right = line.rstrip().split(" - ", 1)
        fields = left.split()
        fs, source = right.split()[:2]
        dev = fields[2]
        if fs not in FILESYSTEMS and not (include_blocks and dev in nodes):
            continue
        if fs == "btrfs":
            dev = aliases.get(unescape(source))
        if dev not in nodes:
            continue
        devices = pools.get(dev, [dev]) if fs == "btrfs" else [dev]
        names = "+".join(nodes[d].name for d in devices if d in nodes)
        key = f"{fs}/{names}"
        path = unescape(fields[4])
        group = groups.setdefault(key, (fs, devices, []))
        group[2].append((path, fields[0]))
    return nodes, groups


def measure(path, mount_id):
    # Un desmontaje concurrente no debe atribuir el volumen padre a la unidad.
    fd = os.open(path, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = Path(f"/proc/self/fdinfo/{fd}").read_text()
        if not re.search(rf"^mnt_id:\s+{re.escape(mount_id)}$", info, re.M):
            raise OSError("Montaje sustituido")
        stats = os.fstatvfs(fd)
    finally:
        os.close(fd)
    unit = stats.f_frsize or stats.f_bsize
    if not stats.f_blocks or not unit:
        raise ValueError("Capacidad desconocida")
    return Usage(stats.f_blocks * unit, (stats.f_blocks - stats.f_bfree) * unit,
                 max(0, stats.f_bavail) * unit)


class Local:
    def __init__(self, interval=60, *, sys=Path("/sys"),
                 mounts=Path("/proc/self/mountinfo"), probe=measure):
        if interval <= 0:
            raise ValueError("Intervalo inválido")
        self.interval, self.sys, self.mounts, self.probe = interval, sys, mounts, probe

    def read(self):
        with self.mounts.open(errors="surrogateescape") as stream:
            nodes, groups = inventory(stream, self.sys)
        return self.mounted_rows(nodes, groups)

    def mounted_rows(self, nodes, groups):
        result = []
        for key, (fs, devices, paths) in groups.items():
            disks = set().union(*(members(nodes[d]) for d in devices if d in nodes))
            if not disks:
                continue
            info = [describe(d) for d in disks]
            medium = "+".join(sorted({kind for kind, _, _ in info}))
            external = any(ext for _, ext, _ in info)
            usage = None
            status = "reposo" if any(sleep for _, _, sleep in info) else "error"
            paths.sort(key=lambda pair: len(pair[0]))
            if status != "reposo":
                for path, mount_id in paths:
                    try:
                        usage = self.probe(path, mount_id)
                    except (OSError, ValueError):
                        continue
                    status = "ok"
                    break
            result.append(Sample(key, status, usage, fs, medium, external,
                                 identity=paths[0][1], mounted=True))
        return result
