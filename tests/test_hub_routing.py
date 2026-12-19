from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HubRoutingTests(unittest.TestCase):
    def test_related_video_routes_and_sequential_multi_leaf_rule(self):
        catalog = json.loads((ROOT / "docs" / "skill-consolidation" / "hub-catalog.json").read_text(encoding="utf-8"))
        video3d = next(h for h in catalog["hubs"] if h["id"] == "hub-video-3d")
        related = {leaf["name"]: leaf["path"] for leaf in video3d.get("related_leaves", [])}
        self.assertIn("three-procedural-scenes", related)
        self.assertTrue((ROOT / related["three-procedural-scenes"]).exists())
        md = (ROOT / "docs" / "skill-consolidation" / "hubs" / "hub-video-3d" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("three-procedural-scenes", md)
        self.assertIn("Related leaves", md)
        code_hub = next(h for h in catalog["hubs"] if h["id"] == "hub-video-code")
        code_related = {leaf["name"]: leaf["path"] for leaf in code_hub.get("related_leaves", [])}
        self.assertIn("hyperframes", code_related)
        self.assertTrue((ROOT / code_related["hyperframes"]).exists())
        code_md = (ROOT / "docs" / "skill-consolidation" / "hubs" / "hub-video-code" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("hyperframes", code_md)
        for hub in catalog["hubs"]:
            text = (ROOT / "docs" / "skill-consolidation" / "hubs" / hub["id"] / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("open the matching leaves in sequence", text)


if __name__ == "__main__":
    unittest.main()
