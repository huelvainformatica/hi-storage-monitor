"""Contrato del paquete visual, sin acceder a una sesión ni a cuentas."""
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree

from hi_storage import __version__

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "plasmoid"
ASSETS = PACKAGE / "contents/images"


class Appearance(unittest.TestCase):
    def test_version_and_plugin_id(self):
        meta = json.loads((PACKAGE / "metadata.json").read_text())["KPlugin"]
        self.assertEqual(meta["Version"], __version__)
        self.assertEqual(meta["Id"], "es.huelvainformatica.storagemonitor")
        self.assertIn(__version__, (PACKAGE / "contents/ui/Preferences.qml").read_text())

    def test_visual_settings(self):
        tree = ElementTree.parse(PACKAGE / "contents/config/main.xml")
        names = {node.attrib["name"] for node in tree.findall(".//{*}entry")}
        self.assertEqual(names, {"glassOpacity", "reduceMotion"})

    def test_vectors_embedded(self):
        for name in "usb ssd hdd nvme encrypted lock external expand compact settings refresh manage plus back save info edit down up cloud close halo".split():
            with self.subTest(name=name):
                root = ElementTree.parse(ASSETS / (name + ".svg")).getroot()
                self.assertIn("viewBox", root.attrib)
                self.assertFalse(root.findall(".//{*}image"))
        for qml in (PACKAGE / "contents/ui").glob("*.qml"):
            self.assertNotIn("icon.name:", qml.read_text())

    def test_branding_embedded(self):
        for name in ("hi", "drive", "hetzner"):
            data = (ASSETS / (name + ".png")).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            if name == "hi":
                from PySide6.QtGui import QImage
                self.assertTrue(QImage.fromData(data).hasAlphaChannel())
                self.assertEqual(data[16:20], data[20:24])

    def test_no_remote_or_personal_assets(self):
        for path in (PACKAGE / "contents/ui").glob("*.qml"):
            for line in path.read_text().splitlines():
                self.assertNotIn("/home/", line)
                if "https:" in line:
                    self.assertIn('onClicked: Qt.openUrlExternally("https://huelvainformatica.com/")', line)

    def test_default_glass(self):
        tree = ElementTree.parse(PACKAGE / "contents/config/main.xml")
        self.assertEqual(tree.findtext(".//{*}entry[@name='glassOpacity']/{*}default"), "90")

    def test_light_logo(self):
        from PySide6.QtGui import QImage
        image = QImage(str(ASSETS / "hi.png"))
        for x in (350, 530):
            pixel = image.pixelColor(x, 435)
            self.assertGreater(min(pixel.getRgb()), 235)
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)

    def test_about_credits(self):
        text = (PACKAGE / "contents/ui/Preferences.qml").read_text()
        for credit in ("Versión " + __version__, "Creado por Huelva Informática",
                       "Dirección artística y técnica de Azul", "Responsable del proyecto: Gonzalo",
                       "Desarrollo: Codex", "https://huelvainformatica.com/"):
            self.assertIn(credit, text)
