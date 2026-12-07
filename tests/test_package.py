from pathlib import Path
import json
import unittest


ROOT = Path(__file__).resolve().parent.parent


class PackageTests(unittest.TestCase):
    def test_marketplace_points_to_complete_versioned_package(self):
        catalog = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
        item, = catalog["plugins"]
        package = ROOT / item["source"]["path"]
        manifest = json.loads((package / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], item["name"])
        self.assertEqual(manifest["repository"], "https://github.com/jgangini/codex-plugin-brain")
        settings = manifest["extensions"]["com.openai"]
        self.assertLessEqual(len(settings["interface"]["shortDescription"]), 30)
        onboarding = (package / settings["onboardingSkill"]).read_text(encoding="utf-8")
        self.assertIn("name: setup-brain", onboarding)
        for field in ("logo", "composerIcon"):
            self.assertEqual((package / settings["interface"][field]).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_compose_publishes_only_loopback(self):
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertRegex(compose, r'(?m)^\s+- "127\.0\.0\.1:\$\{BRAIN_LOCAL_PORT:-8765\}:8765"$')
        self.assertIn("read_only: true", compose)
        self.assertIn("no-new-privileges:true", compose)


if __name__ == "__main__":
    unittest.main()
