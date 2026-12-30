from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from hi_storage.model import Monitor, Sample, Usage
from hi_storage.providers.hardware import Hardware
from hi_storage.settings import Settings
from hi_storage.service import Engine, present


class Dynamic(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mounts = self.root / "mounts"
        self.mounts.touch()
        self.block = self.root / "class/block"
        self.block.mkdir(parents=True)
        self.probe = Mock(return_value=Usage(100, 25, 75))
        self.provider = Hardware(sys=self.root, mounts=self.mounts, udev=self.root,
                                 probe=self.probe)
        self.monitor = Monitor(self.provider)

    def disk(self, name="nvme1n1", dev="259:3", usb=False):
        path = self.root / ("usb1" if usb else "pci") / name
        (path / "device").mkdir(parents=True)
        (path / "dev").write_text(dev)
        (path / "size").write_text("1953125000")
        (path / "removable").write_text(str(int(usb)))
        (self.block / name).symlink_to(path)
        (self.root / ("b" + dev)).write_text("E:ID_SERIAL=private-" + name)
        return path

    def test_hotplug_terabyte_and_usb(self):
        self.assertEqual(self.monitor.refresh(), [])
        self.disk()
        disk, = self.monitor.refresh()
        self.assertEqual(disk.physical, 10**12)
        self.assertIsNone(disk.usage)
        self.assertNotIn("private", str(present([disk], {})))
        self.disk("sdc", "8:32", True)
        self.assertEqual(len(self.monitor.refresh()), 2)
        (self.block / "sdc").unlink()
        self.assertEqual(self.monitor.refresh(), [disk])

    def test_capacity_mount_unmount(self):
        path = self.disk()
        initial, = self.monitor.refresh()
        self.mounts.write_text("1 0 259:3 / /mnt rw - ext4 /dev/nvme1n1 rw\n")
        active, = self.monitor.refresh()
        self.assertTrue(active.mounted)
        self.assertEqual(initial.key, active.key)
        (path / "size").write_text("100")
        self.probe.return_value = Usage(200, 150, 50)
        changed, = self.monitor.refresh()
        self.assertEqual(changed.physical, 51200)
        self.assertEqual(changed.usage.percent, 75)
        self.mounts.write_text("")
        self.assertEqual(self.monitor.refresh()[0].status, "unmounted")
        self.assertIsNone(self.monitor.refresh()[0].usage)

    def test_luks_identity_and_btrfs(self):
        base = self.disk()
        (self.root / "b259:3").write_text("E:ID_FS_TYPE=crypto_LUKS\nE:ID_FS_UUID=fake")
        locked, = self.monitor.refresh()
        self.assertEqual(locked.status, "locked")
        dm = self.disk("dm-0", "253:0")
        (dm / "dm").mkdir()
        (dm / "dm/uuid").write_text("CRYPT-LUKS2-fake")
        (dm / "slaves").mkdir()
        (dm / "slaves/nvme1n1").symlink_to(base)
        unlocked, = self.monitor.refresh()
        self.assertEqual(unlocked.status, "unmounted")
        self.assertEqual(unlocked.key, locked.key)
        self.mounts.write_text("1 0 0:7 / / rw - btrfs /dev/dm-0 rw\n"
                               "2 0 0:8 / /home rw - btrfs /dev/dm-0 rw\n")
        mounted, = self.monitor.refresh()
        self.assertTrue(mounted.encrypted)
        self.assertEqual(mounted.key, locked.key)
        self.probe.assert_called_once()

    def test_preferences_detach_and_restart(self):
        self.disk()
        row, = self.monitor.refresh()
        path = self.root / "xdg/preferences.json"
        opts = dict(alias="Sistema B", hidden=True, order=3)
        Settings(path).save(row.key, opts)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(present([], Settings(path).data), [])
        result, = present([row], Settings(path).data)
        self.assertEqual(result["name"], "Sistema B")
        self.assertTrue(result["hidden"])
        self.assertEqual(result["order"], 3)
        with self.assertRaises(ValueError):
            Settings(path).save(row.key, dict(opts, order=-1))

    def test_efi_and_swap(self):
        self.disk()
        self.mounts.write_text("1 0 259:3 / /boot/efi rw - vfat /dev/nvme1n1 rw\n")
        self.assertTrue(self.monitor.refresh()[0].hidden)
        self.mounts.write_text("")
        (self.root / "b259:3").write_text("E:ID_FS_TYPE=swap")
        self.assertTrue(self.monitor.refresh()[0].hidden)

    def test_thresholds_unknown_and_over_quota(self):
        self.assertEqual(Sample("x", "ok", Usage(None, 9, None)).color(), "gris")
        for value, color in [(95,"rojo"), (85,"naranja"), (70,"amarillo"), (69,"verde")]:
            self.assertEqual(Sample("x", "ok", Usage(100, value, 0)).color(), color)

    def test_suspend_resume(self):
        engine = Mock()
        params = Mock()
        for sleep in [True, False]:
            params.unpack.return_value = (sleep,)
            Engine.event(engine, None, None, "", "", "PrepareForSleep", params)
        engine.schedule.assert_called_once()

    def test_udisks_event_and_coalescing(self):
        engine = Engine.__new__(Engine)
        engine.timer = 0
        with patch("hi_storage.service.GLib.timeout_add", return_value=7) as timer:
            for event in ("InterfacesAdded", "InterfacesRemoved"):
                engine.event(None, None, "", "", event, None)
            timer.assert_called_once()

    def test_timeout_and_idle(self):
        engine = Mock(active=0)
        self.assertFalse(Engine.timeout(engine))
        engine.publish.assert_called_once()
        with patch("hi_storage.service.time.monotonic", return_value=181):
            self.assertFalse(Engine.tick(engine))
            engine.loop.quit.assert_called_once()

    def test_virtual_devices_hidden_but_selectable(self):
        self.disk("zram0", "252:0")
        self.mounts.write_text("1 0 0:27 / /tmp rw - tmpfs tmpfs rw\n")
        rows = self.monitor.refresh()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r.hidden for r in rows))
        self.assertFalse(present(rows, {r.key: {"hidden": False} for r in rows})[0]["hidden"])
        self.probe.assert_not_called()

    def test_system_bus_unavailable(self):
        from gi.repository import GLib
        engine = Engine.__new__(Engine)
        with patch("hi_storage.service.Gio.bus_get_sync", side_effect=GLib.Error()):
            engine.subscribe()
        self.assertFalse(hasattr(engine, "system"))
        engine.loop = Mock()
        engine.schedule = Mock()
        engine.active = float("inf")
        self.assertTrue(engine.tick())
        engine.schedule.assert_called_once()

    def test_installer_lifecycle(self):
        import os
        import subprocess
        import sys
        data = self.root / "data"
        cfg = self.root / "cfg"
        env = dict(os.environ, XDG_DATA_HOME=str(data), XDG_CONFIG_HOME=str(cfg))

        def manage(*args):
            subprocess.run([sys.executable, "-B", "tools/manage.py", *args], env=env, check=True)

        pref = cfg / "hi-storage-monitor/preferences.json"
        Settings(pref).save("example", dict(alias="test", order=1, hidden=False))
        manage("install")
        manage("update")
        service = data / "dbus-1/services/es.huelvainformatica.StorageMonitor.service"
        self.assertTrue(service.is_file())
        manage("uninstall")
        self.assertFalse(service.exists())
        self.assertTrue(pref.is_file())
        manage("uninstall", "--purge")
        self.assertFalse(pref.exists())
