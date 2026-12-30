from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from hi_storage.model import Monitor, Sample, Usage
from hi_storage.providers.local import Local, measure
from hi_storage.providers.google_drive import GoogleDrive, parse_quota
from hi_storage.providers.hetzner import Hetzner, from_bytes


class EngineTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.mounts = self.root / "mountinfo"
        self.mounts.touch()
        self.block = self.root / "class/block"
        self.block.mkdir(parents=True)
        self.probe = Mock(return_value=Usage(100, 70, 25))
        self.monitor = Monitor(Local(sys=self.root, mounts=self.mounts, probe=self.probe))

    def disk(self, name="sda", dev="8:0", rotation="0", bus="ata"):
        disk = self.root / "devices" / bus / name
        (disk / "queue").mkdir(parents=True)
        (disk / "device/power").mkdir(parents=True)
        (disk / "dev").write_text(dev)
        (disk / "queue/rotational").write_text(rotation)
        (self.block / name).symlink_to(disk)
        return disk

    def mount(self, path="/", dev="8:0", fs="ext4", source="sda", mid=1):
        with self.mounts.open("a") as out:
            out.write(f"{mid} 0 {dev} / {path} rw - {fs} /dev/{source} rw\n")

    def test_btrfs_luks_partition(self):
        disk = self.disk("nvme0n1", "259:0")
        partition = disk / "nvme0n1p2"
        partition.mkdir()
        (partition / "partition").touch()
        dm = self.disk("dm-0", "253:0")
        (dm / "dm").mkdir()
        (dm / "dm/name").write_text("crypt")
        (dm / "slaves").mkdir()
        (dm / "slaves/part").symlink_to(partition)
        for i, path in enumerate(["/home", "/", "/srv"]):
            self.mount(path, f"0:{i}", "btrfs", "mapper/crypt", i)
        row, = self.monitor.refresh()
        self.assertEqual(row.medium, "NVMe")
        self.probe.assert_called_once_with("/", "1")

    def test_virtual(self):
        self.disk("zram0")
        self.mount()
        self.mount("/tmp", fs="tmpfs")
        self.mount("/remote", fs="nfs")
        self.mount("/unknown", dev="0:1")
        self.assertEqual(self.monitor.refresh(), [])
        self.probe.assert_not_called()

    def test_usb_hdd(self):
        self.disk(rotation="1", bus="usb2")
        self.mount(r"/mnt/a\040b")
        row, = self.monitor.refresh()
        self.assertTrue(row.external)
        self.assertEqual(row.medium, "HDD")
        self.probe.assert_called_once_with("/mnt/a b", "1")

    def test_sleep(self):
        disk = self.disk()
        self.mount()
        (disk / "device/power/runtime_status").write_text("suspended")
        self.assertEqual(self.monitor.refresh()[0].status, "reposo")
        self.probe.assert_not_called()

    def test_cache_error_and_recovery(self):
        self.disk()
        self.mount()
        good, = self.monitor.refresh()
        self.assertEqual(good.medium, "SSD")
        self.assertTrue(good.stale(good.last_success + timedelta(seconds=121), 60))
        self.probe.side_effect = PermissionError("privado")
        bad, = self.monitor.refresh()
        self.assertEqual(bad.usage, good.usage)
        self.assertEqual(bad.last_success, good.last_success)
        self.assertEqual(bad.color(), "gris")
        self.assertNotIn("privado", repr(bad))
        self.probe.side_effect = None
        self.assertEqual(self.monitor.refresh()[0].status, "ok")
        self.mounts.unlink()
        self.assertEqual(self.monitor.refresh()[0].status, "error")

    def test_remount_and_disconnect(self):
        self.disk()
        self.mount()
        self.monitor.refresh()
        self.mounts.write_text("")
        self.mount(mid=2)
        self.probe.side_effect = OSError()
        self.assertIsNone(self.monitor.refresh()[0].usage)
        self.mounts.write_text("")
        self.assertEqual(self.monitor.refresh(), [])

    def test_changed_mount(self):
        with self.assertRaises(OSError):
            measure("/", "impossible")

    @patch("os.fstatvfs")
    def test_reserved_blocks(self, probe):
        probe.return_value = SimpleNamespace(f_blocks=100, f_bfree=30, f_bavail=20,
                                             f_frsize=4096)
        with patch.object(Path, "read_text", return_value="mnt_id: 1\n"):
            self.assertEqual(measure("/", "1"), Usage(409600, 286720, 81920))

    def test_colors(self):
        colors = [Sample("x", "ok", Usage(100, n, 100-n)).color()
                  for n in (69, 70, 84, 85, 94, 95)]
        self.assertEqual(colors, ["verde", "amarillo", "amarillo", "naranja",
                                  "naranja", "rojo"])

    def test_remote_disabled(self):
        for provider in [Hetzner(), GoogleDrive()]:
            row, = Monitor(provider).refresh()
            self.assertIsNone(row.usage)
            self.assertEqual(row.status, "sin_configurar")

    def test_synthetic_quota(self):
        self.assertEqual(parse_quota(dict(usage="75", limit="100", usageInDrive="60",
                                          usageInDriveTrash="2")), Usage(100, 75, 25, 60, 2))
        self.assertIsNone(parse_quota({"usage": "42"}).percent)
        self.assertEqual(from_bytes(100, 20), Usage(100, 20, 80))
        with self.assertRaises(ValueError):
            parse_quota({})


if __name__ == "__main__":
    unittest.main()
