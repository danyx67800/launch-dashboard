"""Prove senza rete sul pacchetto umbrelOS: store, scheda, compose e immagine dicono la stessa cosa. Uso: python test/pacchetto.py"""
import re, struct, unittest
from pathlib import Path

R = Path(__file__).parents[1]; APP = R / "lanci-dashboard"
STORE, SCHEDA, COMPOSE, DOCKER = ((R / f).read_text() for f in ("umbrel-app-store.yml", "lanci-dashboard/umbrel-app.yml", "lanci-dashboard/docker-compose.yml", "Dockerfile"))
def campo(t, n): return re.search(rf'^{n}: "?([^"\n]*)"?$', t, re.M)[1]


class Pacchetto(unittest.TestCase):
    def test_identificativi(self):
        i = campo(SCHEDA, "id"); self.assertEqual(i, APP.name); self.assertTrue(i.startswith(campo(STORE, "id") + "-")); self.assertIn(f"APP_HOST: {i}_server_1", COMPOSE)

    def test_versione_e_immagine(self):
        m = re.search(r"image: ghcr\.io/([a-z0-9-]+/[a-z0-9-]+):([0-9.]+)(@sha256:[0-9a-f]{64})?$", COMPOSE, re.M); self.assertEqual(f"https://github.com/{m[1]}", campo(SCHEDA, "repo"))
        if m[3]: self.assertRegex(m[2], r"^\d+\.\d+\.\d+$")

    def test_porte(self):
        p = re.search(r"APP_PORT: (\d+)", COMPOSE)[1]; self.assertIn(f'"--port", "{p}"', DOCKER); self.assertIn(f"EXPOSE {p}", DOCKER); self.assertNotIn("ports:", COMPOSE)

    def test_permessi(self):
        for x in ('user: "1000:1000"', "read_only: true", "no-new-privileges:true", "- ALL", "${APP_DATA_DIR}/data/dati:/dati"): self.assertIn(x, COMPOSE)
        self.assertTrue((APP / "data/dati/.gitkeep").exists()); self.assertNotIn("privileged:", COMPOSE)

    def test_immagini_della_scheda(self):
        for u in re.findall(r"https://raw\S+", SCHEDA):
            f = R / u.split("/main/")[1]; self.assertTrue(f.is_file(), u); self.assertIn(f.suffix, (".png", ".jpg"))            # GitHub non serve gli SVG come immagini
        self.assertEqual(struct.unpack(">II", (APP / "icon.png").read_bytes()[16:24]), (512, 512))


if __name__ == "__main__":
    unittest.main()
