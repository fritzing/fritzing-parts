import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]

WRAPPER = """
import os
import runpy
import sys

os.EX_DATAERR = getattr(os, "EX_DATAERR", 65)
os.EX_OK = getattr(os, "EX_OK", 0)

sys.argv = sys.argv[1:]
sys.path.insert(0, os.getcwd())

runpy.run_path(sys.argv[0], run_name="__main__")
"""


class ConnectorReferenceTests(unittest.TestCase):

    def check_fixture(self, bottom_id, bottom_mapping):
        module = ET.Element(
            "module",
            moduleId="regression.connector.references"
        )

        views = ET.SubElement(module, "views")
        pcb = ET.SubElement(views, "pcbView")

        layers = ET.SubElement(
            pcb, "layers", image="pcb/regression.svg"
        )

        for layer in ("copper0", "copper1"):
            ET.SubElement(layers, "layer", layerId=layer)

        connectors = ET.SubElement(module, "connectors")

        connector = ET.SubElement(
            connectors,
            "connector",
            id="connector0",
            name="Test contact",
            type="male"
        )

        connector_views = ET.SubElement(connector, "views")
        pcb_view = ET.SubElement(connector_views, "pcbView")

        ET.SubElement(
            pcb_view,
            "p",
            layer="copper1",
            svgId="connector0pad"
        )

        if bottom_mapping is not None:
            ET.SubElement(
                pcb_view,
                "p",
                layer="copper0",
                svgId=bottom_mapping
            )

        svg = ET.Element(
            "svg",
            {
                "xmlns": "http://www.w3.org/2000/svg",
                "width": "10mm",
                "height": "10mm",
                "viewBox": "0 0 10 10"
            }
        )

        def pad(parent, identifier):
            ET.SubElement(
                parent,
                "circle",
                {
                    "id": identifier,
                    "cx": "5",
                    "cy": "5",
                    "r": "2",
                    "fill": "none",
                    "stroke": "#f7bd13",
                    "stroke-width": "1"
                }
            )

        top = ET.SubElement(svg, "g", id="copper1")

        if bottom_id == "connector0pad":
            bottom = ET.SubElement(top, "g", id="copper0")
            pad(bottom, "connector0pad")
        else:
            pad(top, "connector0pad")
            bottom = ET.SubElement(svg, "g", id="copper0")
            pad(bottom, bottom_id)

        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp) / "regression.fzpz"

            with ZipFile(package, "w", ZIP_DEFLATED) as archive:
                archive.writestr(
                    "part.regression.fzp",
                    ET.tostring(module, encoding="utf-8")
                )

                archive.writestr(
                    "svg.pcb.regression.svg",
                    ET.tostring(svg, encoding="utf-8")
                )

            env = dict(os.environ)
            env["PYTHONUTF8"] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"

            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    WRAPPER,
                    str(ROOT / "fzp_checker.py"),
                    str(package),
                    "-c",
                    "missing_connector_refs"
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=30
            )

            output = result.stdout + result.stderr

            self.assertNotIn("Traceback", output)
            self.assertIn(result.returncode, (0, 65))

            match = re.search(
                r"Errors found:\s*(\d+)",
                output
            )

            self.assertIsNotNone(match, output)

            return int(match.group(1)), output

    def test_conventional_shared_pad(self):
        errors, output = self.check_fixture(
            "connector0pad",
            "connector0pad"
        )
        self.assertEqual(errors, 0, output)

    def test_explicit_bottom_pad(self):
        errors, output = self.check_fixture(
            "connector0pad_bottom",
            "connector0pad_bottom"
        )
        self.assertEqual(errors, 0, output)

    def test_missing_bottom_mapping(self):
        errors, output = self.check_fixture(
            "connector0pad_bottom",
            None
        )
        self.assertEqual(errors, 1, output)
        self.assertIn("connector0pad_bottom", output)

    def test_incorrect_bottom_mapping(self):
        errors, output = self.check_fixture(
            "connector0pad_bottom",
            "connector0pad"
        )
        self.assertEqual(errors, 1, output)
        self.assertIn("connector0pad_bottom", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
