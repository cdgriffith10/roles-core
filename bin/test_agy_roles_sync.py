"""Unit tests for bin/agy-roles-sync.py."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("agy_roles_sync", Path(__file__).with_name("agy-roles-sync.py"))
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestAgyRolesSync(unittest.TestCase):
    def test_model_mapping_preserves_tiers(self):
        # fails if sonnet/opus/haiku fail to map to AGY flash/inherit/flash_lite or omitted model crashes
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            (src / "a.md").write_text("---\nname: a\nmodel: sonnet\ndescription: A\ntools: WebSearch, WebFetch\n---\nBody A\n")
            (src / "b.md").write_text("---\nname: b\nmodel: opus\ndescription: B\ntools: Read, Agent\n---\nBody B\n")
            (src / "c.md").write_text("---\nname: c\nmodel: haiku\ndescription: C\ntools: Bash\n---\nBody C\n")
            (src / "d.md").write_text("---\nname: d\ndescription: D\ntools: Read\n---\nBody D\n")

            out_a, drop_a = sync.convert("a", src_dir=src)
            meta_a, _ = sync.parse(out_a)
            self.assertEqual(meta_a["model"], "flash")
            self.assertEqual(meta_a["tools"], "[search_web]")
            self.assertEqual(drop_a, [])

            out_b, _ = sync.convert("b", src_dir=src)
            meta_b, _ = sync.parse(out_b)
            self.assertEqual(meta_b["model"], "inherit")
            self.assertEqual(meta_b["tools"], "[read_file, invoke_subagent, send_message, manage_subagents]")

            out_c, _ = sync.convert("c", src_dir=src)
            meta_c, _ = sync.parse(out_c)
            self.assertEqual(meta_c["model"], "flash_lite")
            self.assertEqual(meta_c["tools"], "[run_command, manage_task]")

            out_d, _ = sync.convert("d", src_dir=src)
            meta_d, _ = sync.parse(out_d)
            self.assertNotIn("model", meta_d)

    def test_sync_repo_roles_pins_finder_to_flash_and_writes_plugin(self):
        # fails if repo roles sync fails or finder is not pinned to Carbon/flash web-only
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "agents"
            plugin = tmp_path / "plugin"
            src.mkdir()
            for role in sync.ROLES:
                role_file = REPO_ROOT / "roles" / role / f"{role}.md"
                (src / f"{role}.md").write_text(role_file.read_text())

            sync.main(roles=sync.ROLES, src_dir=src, plugin_dir=plugin)

            manifest = json.loads((plugin / "plugin.json").read_text())
            self.assertEqual(manifest["name"], "drake-roles")

            finder_meta, finder_body = sync.parse((plugin / "agents" / "finder.md").read_text())
            self.assertEqual(finder_meta["model"], "flash")
            self.assertEqual(finder_meta["tools"], "[search_web]")
            self.assertIn("Carbon/Sonnet", finder_body)

            analyst_meta, _ = sync.parse((plugin / "agents" / "analyst.md").read_text())
            self.assertEqual(analyst_meta["model"], "inherit")

            builder_meta, _ = sync.parse((plugin / "agents" / "builder.md").read_text())
            self.assertEqual(builder_meta["model"], "flash")


if __name__ == "__main__":
    unittest.main()
