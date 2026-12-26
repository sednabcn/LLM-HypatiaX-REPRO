import io
import tarfile
import unittest
import zipfile

from scripts.ci.scan_pilot_novelty_artifacts import scan_bytes, scan_text


class PilotArtifactScanTests(unittest.TestCase):
    def test_candidate_terms_are_reported_with_line_numbers(self):
        hits = scan_text("header\nNewton cooling law\ncentripetal acceleration", "fixture.txt")
        families = {hit["family"] for hit in hits}
        self.assertIn("PHY-01_newton_cooling", families)
        self.assertIn("PHY-06_centripetal_acceleration", families)
        self.assertTrue(all(hit["line"] in (2, 3) for hit in hits))

    def test_zip_text_member_is_scanned(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("results/run.txt", "Archimedes buoyancy force")
        hits, notes = scan_bytes(buffer.getvalue(), "fixture.zip")
        self.assertFalse(notes)
        self.assertTrue(any(hit["family"] == "PHY-05_archimedes_buoyancy"
                            and hit["source"] == "fixture.zip!results/run.txt"
                            for hit in hits))

    def test_tar_text_member_is_scanned(self):
        payload = b"linear thermal expansion coefficient"
        buffer = io.BytesIO()
        info = tarfile.TarInfo("archive/report.md")
        info.size = len(payload)
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            archive.addfile(info, io.BytesIO(payload))
        hits, notes = scan_bytes(buffer.getvalue(), "fixture.tar")
        self.assertFalse(notes)
        self.assertTrue(any(hit["family"] == "PHY-07_linear_thermal_expansion"
                            for hit in hits))

    def test_binary_is_explicitly_reported_as_skipped(self):
        hits, notes = scan_bytes(b"\x00\x01\x02", "binary.bin")
        self.assertFalse(hits)
        self.assertEqual(len(notes), 1)
        self.assertIn("binary", notes[0])

    def test_gzip_text_member_is_scanned(self):
        import gzip
        hits, notes = scan_bytes(gzip.compress(b"damped oscillatory exponential sine"),
                                 "fixture.txt.gz")
        self.assertFalse(notes)
        self.assertTrue(any(hit["family"] == "SYN-03_damped_oscillatory"
                            for hit in hits))


if __await__:
    pass


if __name__ == "__main__":
    unittest.main()
