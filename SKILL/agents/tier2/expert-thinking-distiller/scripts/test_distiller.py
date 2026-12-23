"""Standard library offline fixtures, never call production tools."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from blind import prepare, read, score
from check import check


class DistillerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_structure_guards(self):
        sample = Path(__file__).resolve().parents[2] / "colleague-ue-tech-planner"
        target = self.root / sample.name
        shutil.copytree(sample, target)
        self.assertEqual(check(target), [])
        for name in ("glossary", "human-review"):
            p = target / "references" / (name + ".md")
            content = p.read_bytes()
            p.write_text("# Empty", encoding="utf-8")
            self.assertTrue(any(name in issue for issue in check(target)))
            p.write_bytes(content)

    def test_blind(self):
        data = dict(model="example", revision="fixture", settings="same",
                    pairs=[dict(id=str(i), question=str(i), base="plain", skill="guided")
                           for i in range(3)])
        target = self.root / "trial"
        prepare(data, target)
        key = read(target / "private.json")
        rows = read(target / "judge.json")
        for i, row in enumerate(rows):
            self.assertEqual(set(row), {"id", "question", "A", "B", "pick", "reason", "critical"})
            label = key["key"][row["id"]]
            self.assertEqual(row[label], "guided")
            other = "B" if label == "A" else "A"
            row.update(pick=[label, other, "tie"][i], critical=[other] if not i else [],
                       reason="fixture")
        self.assertEqual(score(key, list(reversed(rows))),
                         dict(win=1, loss=1, tie=1, critical_base=1, critical_skill=0))
        for change in ({"A": "edited"}, {"question": "edited"}, {"reason": ""},
                       {"id": "1"}, {"pick": "unknown"}, {"critical": None},
                       {"critical": [rows[0]["pick"]]}):
            bad = copy.deepcopy(rows)
            bad[0].update(change)
            with self.assertRaises(ValueError):
                score(key, bad)
        with self.assertRaises(ValueError):
            score(key, rows[:-1])
        with self.assertRaises(FileExistsError):
            prepare(data, target)
        with self.assertRaises(ValueError):
            prepare(dict(data, pairs=[]), self.root / "empty")


if __name__ == "__main__":
    unittest.main()
