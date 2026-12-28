"""Offline tests of the actual certificate-date client with synthetic TLS ports."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


class CertificateDateTests(unittest.TestCase):
    def run_fixture(self, *defines):
        with tempfile.TemporaryDirectory(prefix="dtt-certificate-dates-") as directory:
            temporary = Path(directory)
            source = temporary / "main.cpp"
            source.write_text((HERE / "fixture.cpp.in").read_text())
            executable = temporary / "certificate-dates"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra",
                "-Werror", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                *defines,
                "-I", str(HERE), "-I", str(ROOT / "lib/FirmwareUpdateProtocol/src"),
                str(source), "-o", str(executable),
            ], check=True)
            subprocess.run([str(executable)], check=True)

    def test_calendar_chain_and_client_dispatch(self):
        self.run_fixture()

    def test_sdk_checked_dates_need_only_a_plausible_clock(self):
        self.run_fixture("-DMBEDTLS_HAVE_TIME_DATE")

    def test_every_application_tls_consumer_uses_the_date_client(self):
        wifi = (ROOT / "src/wifiSettings.cpp").read_text()
        updater = (ROOT / "lib/FirmwareUpdateProtocol/src/FirmwareUpdateRuntime.cpp").read_text()
        header = (ROOT / "lib/FirmwareUpdateProtocol/src/CertificateDateClient.h").read_text()
        self.assertIn("DashboardClient<firmware::CertificateDateClient>", wifi)
        self.assertNotIn("DashboardClient<WiFiClientSecure>", wifi)
        self.assertEqual(updater.count("firmware::CertificateDateClient secureClient;"), 3)
        self.assertNotIn("WiFiClientSecure secureClient;", updater)
        self.assertIn("firmware::CertificateDateClient &secureClient", updater)
        for consumer in (wifi, updater):
            self.assertIn("setCACertBundle", consumer)
            self.assertIn("HTTPC_DISABLE_FOLLOW_REDIRECTS", consumer)
        self.assertNotIn("mbedtls_x509_time_is_past(", header)
        self.assertNotIn("mbedtls_x509_time_is_future(", header)
        self.assertNotIn("setInsecure(", header)

    def test_the_load_in_parts_leaves_the_dates_to_the_sdk(self):
        library = ROOT / "lib/FirmwareUpdateProtocol/src"
        updater = (library / "FirmwareUpdateRuntime.cpp").read_text()
        parts = (library / "ArtifactInstall.h").read_text()
        install = updater.split("bool installStreamedArtifact(", 1)[1].split("#else", 1)[0]
        steps = [install.index(step) for step in (
            "#if defined(CONFIG_MBEDTLS_DYNAMIC_BUFFER)",
            "static_assert(SDK_VERIFIES_CERTIFICATE_DATES,",
            'artifact.url.rfind("https://", 0) != 0',
            "if (!waitForValidUtc(error)) return false;",
            "installInParts(artifact, updateCommand, partsError)",
        )]
        self.assertEqual(steps, sorted(steps))
        self.assertIn("config_.crt_bundle_attach = esp_crt_bundle_attach;", parts)
        self.assertNotIn("skip_cert_common_name_check", parts)
        settings = (ROOT / "sdkconfig.staging-v2.defaults").read_text().splitlines()
        self.assertIn("CONFIG_MBEDTLS_DYNAMIC_BUFFER=y", settings)
        self.assertIn("CONFIG_MBEDTLS_HAVE_TIME_DATE=y", settings)


if __name__ == "__main__":
    unittest.main()
