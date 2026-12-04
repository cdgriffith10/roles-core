# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for anonymize.py on synthetic data. Every name here is fictional.

Run: python -I test_anonymize.py -v
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "anonymize.py"
EXAMPLES = HERE / "examples"

_spec = importlib.util.spec_from_file_location("anonymize", SCRIPT)
anonymize = importlib.util.module_from_spec(_spec)
sys.dont_write_bytecode = True
_spec.loader.exec_module(anonymize)

CLIENT_POSTS = [
    "J\U0001d42eniper-Kettle's new Ember Latte is here! Thanks @sunnyside_bakes and "
    "@JuniperKettle #juniperkettlecoffee juniperkettle.com",
    "Sunny says hi. A sunny day at Juniper​Kettle. Better than Brass Lantern Chai? "
    "JUNIPER KETTLE forever. Júniper Kettle.",
]
CLIENT_BIO = ("Small-batch chai in Austin. Owner Rosa Delgado. hello@juniperkettle.com "
              "(512) 555-0143. 1208 E 6th St")


def snapshot(username, bio, website, followers, captions, start=1):
    return {
        "fetched_at": "2026-11-03T14:22:10Z",
        "username": username,
        "http_status": 200,
        "data": {
            "id": f"1784140000000000{start}",
            "username": username,
            "name": username.replace("_", " ").title(),
            "biography": bio,
            "website": website,
            "followers_count": followers,
            "media": {
                "data": [
                    {"id": f"18000000000000{start}{i}", "caption": c, "media_type": "IMAGE",
                     "media_url": f"https://scontent.cdninstagram.com/v/{start}{i}.jpg",
                     "permalink": f"https://www.instagram.com/p/AB{start}{i}/",
                     "timestamp": "2026-11-02T15:04:05+0000", "like_count": 1234 + i,
                     "comments_count": 7}
                    for i, c in enumerate(captions)
                ],
                "paging": {"cursors": {"after": "QVFIUkxyZA"}},
            },
        },
        "error": None,
        "usage": {"call_count": 3},
    }


def write_jsonl(path: Path, records) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                    encoding="utf-8")


def read_jsonl(path: Path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.raw = self.root / "raw"
        self.out = self.root / "datasets"
        self.keydir = self.root / "keys"
        for d in (self.raw, self.out, self.keydir):
            d.mkdir()
        self.key = self.keydir / "key.csv"

    def tearDown(self):
        self._tmp.cleanup()

    def cli(self, *args, env=None):
        e = dict(os.environ)
        e.pop("ANON_KEY_FILE", None)
        e.update(env or {})
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True, env=e)

    def ok(self, *args, **kw):
        r = self.cli(*args, **kw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def make_key(self, path=None):
        path = path or self.key
        self.ok("init", "--key", path)
        self.ok("add", "--key", path, "--type", "client", "--name", "Juniper Kettle",
                "--alias", "@juniperkettle", "--alias", "juniperkettle.com",
                "--alias", "hello@juniperkettle.com", "--alias", "(512) 555-0143")
        self.ok("add", "--key", path, "--type", "person", "--name", "Rosa Delgado",
                "--alias", "=Sunny")
        self.ok("add", "--key", path, "--type", "comp", "--name", "Brass Lantern Chai",
                "--alias", "@brasslanternchai")
        self.ok("add", "--key", path, "--type", "product", "--name", "Ember Latte")
        return path

    def salt_hex(self, path=None):
        with open(path or self.key, newline="") as f:
            for row in csv.DictReader(f):
                if row["entity_id"] == "_salt":
                    return row["name"]
        raise AssertionError("no salt row")

    def write_config(self, text: str, name="cfg.toml") -> Path:
        p = self.root / name
        p.write_text(text, encoding="utf-8")
        return p

    def run_snapshot(self, out_name="ig.jsonl", key=None, config=None):
        src = self.raw / "ig.jsonl"
        write_jsonl(src, [
            snapshot("juniperkettle", CLIENT_BIO, "https://www.juniperkettle.com/menu", 4321,
                     CLIENT_POSTS, start=1),
            snapshot("sunnyside_bakes", "Fresh croissants every Saturday. DM to order!",
                     "www.sunnysidebakes.co", 812,
                     ["Call 512.555.0199 or visit www.sunnysidebakes.co"], start=2),
        ])
        out = self.out / out_name
        r = self.cli("run", "--config", config or EXAMPLES / "instagram_snapshot.toml",
                     "--in", src, "--out", out, "--key", key or self.key)
        return r, src, out


class TestKey(Base):
    def test_init_mode_and_no_overwrite(self):
        self.ok("init", "--key", self.key)
        self.assertEqual(stat.S_IMODE(self.key.stat().st_mode), 0o600)
        before = self.key.read_bytes()
        r = self.cli("init", "--key", self.key)
        self.assertEqual(r.returncode, 2)
        self.assertIn("refusing to overwrite", r.stderr)
        self.assertEqual(self.key.read_bytes(), before)

    def test_add_ids_and_conflicts(self):
        self.make_key()
        r = self.ok("add", "--key", self.key, "--type", "client", "--name", "Copper Pot Tea")
        self.assertIn("client_02", r.stdout)
        r = self.cli("add", "--key", self.key, "--type", "comp", "--name", "Kettle Rivals",
                     "--alias", "@JuniperKettle")
        self.assertEqual(r.returncode, 2)
        self.assertIn("already belongs to client_01", r.stderr)
        r = self.cli("add", "--key", self.key, "--entity", "client_02", "--alias", "CP")
        self.assertEqual(r.returncode, 2)
        self.assertIn("under 3 letters", r.stderr)
        self.ok("add", "--key", self.key, "--entity", "client_02", "--alias", "=CP")
        with open(self.key, newline="") as f:
            ids = [row["entity_id"] for row in csv.DictReader(f)]
        self.assertEqual(ids, ["_salt", "client_01", "person_01", "comp_01", "product_01",
                               "client_02"])

    def test_key_mode_644_refused(self):
        self.make_key()
        os.chmod(self.key, 0o644)
        r, _, out = self.run_snapshot()
        self.assertEqual(r.returncode, 2)
        self.assertIn("chmod 600", r.stderr)
        self.assertFalse(out.exists())

    def test_key_inside_output_dir_refused(self):
        key = self.make_key(self.out / "key.csv")
        r, _, out = self.run_snapshot(key=key)
        self.assertEqual(r.returncode, 2)
        self.assertIn("output directory", r.stderr)
        self.assertFalse(out.exists())

    def test_key_in_git_tree_refused(self):
        self.make_key()
        repo = self.root / "repo"
        (repo / ".git").mkdir(parents=True)
        (repo / "secrets").mkdir()
        moved = repo / "secrets" / "key.csv"
        moved.write_bytes(self.key.read_bytes())
        os.chmod(moved, 0o600)
        r, _, _ = self.run_snapshot(key=moved)
        self.assertEqual(r.returncode, 2)
        self.assertIn("git work tree", r.stderr)
        r = self.cli("init", "--key", repo / "other.csv")
        self.assertEqual(r.returncode, 2)

    def test_location_rules(self):
        lp = anonymize.location_problems
        home = Path.home()
        self.assertTrue(any("~/.claude" in x for x in lp(home / ".claude" / "k.csv")))
        for synced in ("Library/Mobile Documents/com~apple~CloudDocs/k.csv",
                       "Library/CloudStorage/GoogleDrive-x/My Drive/k.csv", "Dropbox/k.csv"):
            self.assertTrue(any("synced" in x for x in lp(home / synced)), synced)
        self.assertEqual(lp(self.keydir / "k.csv", self.out), [])
        self.assertTrue(any("output" in x for x in lp(self.out / "k.csv", self.out)))

    def test_key_from_environment(self):
        self.make_key()
        src = self.raw / "ig.jsonl"
        write_jsonl(src, [snapshot("juniperkettle", "hi", "", 10, ["hello"])])
        r = self.cli("run", "--config", EXAMPLES / "instagram_snapshot.toml", "--in", src,
                     "--out", self.out / "ig.jsonl", env={"ANON_KEY_FILE": str(self.key)})
        self.assertEqual(r.returncode, 0, r.stderr)


class TestSnapshot(Base):
    def setUp(self):
        super().setUp()
        self.make_key()

    def test_full_redaction(self):
        r, src, out = self.run_snapshot()
        self.assertEqual(r.returncode, 0, r.stderr)
        recs = read_jsonl(out)
        jk, sb = recs
        self.assertEqual(jk["username"], "client_01")
        self.assertEqual(jk["data"]["username"], "client_01")
        self.assertNotIn("name", jk["data"])
        self.assertNotIn("usage", jk)
        self.assertNotIn("paging", jk["data"]["media"])
        self.assertEqual(jk["fetched_at"], "2026-11-03")
        self.assertEqual(jk["data"]["followers_count"], "2500-5000")
        self.assertEqual(jk["data"]["website"], "[url:client_01]")
        self.assertEqual(jk["data"]["biography"],
                         "Small-batch chai in Austin. Owner [person_01]. [email] [phone]. [address]")
        p0, p1 = jk["data"]["media"]["data"]
        acct = sb["username"]
        self.assertRegex(acct, r"^acct_[0-9a-f]{16}$")
        self.assertEqual(
            p0["caption"],
            f"[client_01]'s new [product_01] is here! Thanks [{acct}] and [client_01] "
            f"#[client_01] [url:client_01]")
        self.assertEqual(
            p1["caption"],
            "[person_01] says hi. A sunny day at [client_01]. Better than [comp_01]? "
            "[client_01] forever. [client_01].")
        self.assertNotIn("media_url", p0)
        self.assertNotIn("permalink", p0)
        self.assertEqual(p0["timestamp"], "2026-11-02")
        self.assertEqual(p0["like_count"], 1200)
        self.assertEqual(p0["comments_count"], 7)
        self.assertRegex(p0["id"], r"^post_[0-9a-f]{16}$")
        self.assertEqual(sb["data"]["media"]["data"][0]["caption"], "Call [phone] or visit [url]")

        report = json.loads((self.out / "ig.jsonl.anon-report.json").read_text())
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["exit_code"], 0)
        self.assertEqual(report["input"]["rows"], 2)
        self.assertEqual(report["output"]["rows"], 2)
        self.assertGreaterEqual(report["entity_hits"]["client_01"], 8)
        self.assertEqual(report["survivors"]["names_total"], 0)

        review = json.loads((self.raw / "ig.jsonl.anon-review.json").read_text())
        handles = {m["handle"]: m["id"] for m in review["unregistered_mentions"]}
        self.assertEqual(handles, {"sunnyside_bakes": acct})
        self.assertEqual(stat.S_IMODE((self.raw / "ig.jsonl.anon-review.json").stat().st_mode),
                         0o600)

        raw_text = src.read_text(encoding="utf-8")
        for name in ("Juniper", "Rosa Delgado", "Brass Lantern", "Ember Latte"):
            self.assertIn(name, raw_text)
        out_text = out.read_text(encoding="utf-8") + json.dumps(report)
        for name in ("juniper", "rosa", "delgado", "brass", "lantern", "ember", "sunnyside",
                     "Sunny says", "555-01", "6th St", "instagram.com"):
            self.assertNotIn(name.lower(), out_text.lower())

    def test_salt_never_written(self):
        r, _, out = self.run_snapshot()
        self.assertEqual(r.returncode, 0, r.stderr)
        salt = self.salt_hex()
        for p in (out, self.out / "ig.jsonl.anon-report.json"):
            self.assertNotIn(salt, p.read_text())
        self.assertNotIn(salt, r.stdout + r.stderr)

    def test_ids_stable_and_salted(self):
        r1, _, out1 = self.run_snapshot("a.jsonl")
        r2, _, out2 = self.run_snapshot("b.jsonl")
        self.assertEqual(r1.returncode + r2.returncode, 0)
        self.assertEqual(out1.read_bytes(), out2.read_bytes())
        other = self.make_key(self.keydir / "other.csv")
        r3, _, out3 = self.run_snapshot("c.jsonl", key=other)
        self.assertEqual(r3.returncode, 0, r3.stderr)
        a, c = read_jsonl(out1), read_jsonl(out3)
        self.assertEqual(a[0]["username"], c[0]["username"])      # registered: client_01
        self.assertNotEqual(a[1]["username"], c[1]["username"])   # hashed: new salt, new ID

    def test_check_raw_fails_output_passes(self):
        r, src, out = self.run_snapshot()
        self.assertEqual(r.returncode, 0, r.stderr)
        raw = self.cli("check", "--key", self.key, "--in", src)
        self.assertEqual(raw.returncode, 1)
        self.assertIn("client_01", raw.stdout)
        clean = self.cli("check", "--key", self.key, "--in", out)
        self.assertEqual(clean.returncode, 0, clean.stdout)

    def test_name_in_keep_field_blocks_output(self):
        r, _, out = self.run_snapshot()
        self.assertEqual(r.returncode, 0)
        good = out.read_bytes()
        text = (EXAMPLES / "instagram_snapshot.toml").read_text()
        cfg = self.write_config(text.replace(
            '"data.media.data.caption" = { treat = "redact" }',
            '"data.media.data.caption" = { treat = "keep" }'))
        r, _, out = self.run_snapshot(config=cfg)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(out.read_bytes(), good)                    # old output untouched
        report = json.loads((self.out / "ig.jsonl.anon-report.json").read_text())
        self.assertEqual(report["status"], "names_survived")
        self.assertFalse(report["output"]["written"])
        self.assertNotIn("juniper", json.dumps(report).lower())
        self.assertIn("client_01", report["survivors"]["names_by_entity"])


class TestRules(Base):
    def setUp(self):
        super().setUp()
        self.make_key()

    def jsonl_run(self, records, cfg_text, name="t.jsonl"):
        src = self.raw / name
        write_jsonl(src, records)
        cfg = self.write_config(cfg_text)
        out = self.out / name
        r = self.cli("run", "--config", cfg, "--in", src, "--out", out, "--key", self.key)
        report = json.loads((self.out / f"{name}.anon-report.json").read_text())
        return r, out, report

    def test_unlisted_fail_then_drop(self):
        recs = [{"user": "x1", "note": "fine", "extra": {"who": "Juniper Kettle"}}]
        base = '[fields]\nuser = { treat = "id", type = "u" }\nnote = { treat = "keep" }\n'
        r, out, report = self.jsonl_run(recs, base)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(report["unlisted_fields"], ["extra.who"])
        self.assertFalse(out.exists())
        r, out, report = self.jsonl_run(recs, 'unlisted = "drop"\n' + base)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(set(read_jsonl(out)[0]), {"user", "note"})

    def test_email_in_keep_field_exits_3(self):
        recs = [{"note": "write to someone@example.org"}]
        r, out, report = self.jsonl_run(recs, '[fields]\nnote = { treat = "keep" }\n')
        self.assertEqual(r.returncode, 3)
        self.assertEqual(report["survivors"]["residual"][0]["kind"], "email")
        self.assertFalse(out.exists())
        r, out, _ = self.jsonl_run(
            recs, '[fields]\nnote = { treat = "keep", allow_residual = ["email"] }\n')
        self.assertEqual(r.returncode, 0)

    def test_unknown_config_key_exits_2(self):
        r, _, report = self.jsonl_run([{"a": 1}], 'colour = "x"\n[fields]\na = { treat = "keep" }\n')
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown config keys", report["error"])

    def test_evasion_spellings(self):
        texts = ["JUNIPER  KETTLE", "juniper_kettle", "Juniper­Kettle", "J-u-n-i-p-e-r Kettle",
                 "Ｊｕｎｉｐｅｒ Kettle", "Juníper Kettle!",
                 "#JuniperKettleChai", "@juniperkettle.", "visit JuniperKettle.com/order",
                 "ROSA DELGADO", "rosa-delgado", "brasslanternchai2026"]
        recs = [{"t": t} for t in texts]
        r, out, report = self.jsonl_run(recs, '[fields]\nt = { treat = "redact" }\n')
        got = [x["t"] for x in read_jsonl(out)]
        self.assertEqual(r.returncode, 0, json.dumps(report["survivors"]))
        self.assertEqual(got[:4], ["[client_01]"] * 4)
        self.assertEqual(got[4], "[client_01]")
        self.assertEqual(got[5], "[client_01]!")
        self.assertEqual(got[6], "#[client_01]")
        self.assertEqual(got[7], "[client_01].")
        self.assertEqual(got[8], "visit [url:client_01]")
        self.assertEqual(got[9:11], ["[person_01]"] * 2)
        self.assertEqual(got[11], "[comp_01]")

    def test_coordinates_redacted(self):
        recs = [{"t": "we are at lat 30.2672, lon -97.7431 today"}, {"t": "30.26720 -97.74310"},
                {"t": "scored 4.5 of 5, up 0.25"}]
        r, out, _ = self.jsonl_run(recs, '[fields]\nt = { treat = "redact" }\n')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([x["t"] for x in read_jsonl(out)],
                         ["we are at lat [geo] today", "[geo]", "scored 4.5 of 5, up 0.25"])

    def test_case_sensitive_alias(self):
        recs = [{"t": "Sunny opened early"}, {"t": "a sunny morning"}, {"t": "SUNNY"}]
        r, out, _ = self.jsonl_run(recs, '[fields]\nt = { treat = "redact" }\n')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([x["t"] for x in read_jsonl(out)],
                         ["[person_01] opened early", "a sunny morning", "SUNNY"])

    def test_mention_and_username_share_id(self):
        recs = [{"user": "@Sunnyside_Bakes", "t": "love @sunnyside_bakes"},
                {"user": "brasslanternchai", "t": "vs @BrassLanternChai"}]
        cfg = ('[fields]\nuser = { treat = "id", type = "acct", normalize = "handle" }\n'
               't = { treat = "redact" }\n')
        r, out, _ = self.jsonl_run(recs, cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        a, b = read_jsonl(out)
        self.assertEqual(a["t"], f"love [{a['user']}]")
        self.assertEqual(b, {"user": "comp_01", "t": "vs [comp_01]"})

    def test_entity_list(self):
        (self.keydir / "competitors.csv").write_text(
            "name,aliases\nCopper Pot Tea House,@copperpottea\n", encoding="utf-8")
        cfg = ('entity_lists = [{ file = "competitors.csv", type = "comp", name_column = "name",'
               ' alias_column = "aliases" }]\n[fields]\nt = { treat = "redact" }\n')
        recs = [{"t": "Copper Pot Tea House was busy, said @copperpottea"}]
        r, out, report = self.jsonl_run(recs, cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        t = read_jsonl(out)[0]["t"]
        self.assertRegex(t, r"^\[(comp_[0-9a-f]{16})\] was busy, said \[\1\]$")
        self.assertEqual(report["key"]["list_entities"], 1)

    def test_null_container_passes(self):
        recs = [{"data": None, "error": "rate limited"}, {"data": {"id": "7"}, "error": None}]
        cfg = '[fields]\n"data.id" = { treat = "id", type = "x" }\nerror = { treat = "redact" }\n'
        r, out, _ = self.jsonl_run(recs, cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIsNone(read_jsonl(out)[0]["data"])


class TestCsv(Base):
    def setUp(self):
        super().setUp()
        self.make_key()

    def csv_run(self, text, cfg_text, name="t.csv"):
        src = self.raw / name
        src.write_text(text, encoding="utf-8")
        cfg = self.write_config(cfg_text)
        out = self.out / name
        r = self.cli("run", "--config", cfg, "--in", src, "--out", out, "--key", self.key)
        report = json.loads((self.out / f"{name}.anon-report.json").read_text())
        rows = None
        if out.exists():
            with open(out, newline="") as f:
                rows = list(csv.reader(f))
        return r, rows, report

    def test_ga4_preamble(self):
        text = ("# ----------------------------------------\n# Juniper Kettle - GA4\n"
                "# Start date: 20261001\n#\n\nDate,Session source,Sessions\n"
                "20261001,instagram,12\n20261002,juniperkettle.com,3,EXTRA\n")
        cfg = ('csv_skip_prefix = "#"\n[fields]\nDate = { treat = "coarsen", to = "week" }\n'
               '"Session source" = { treat = "redact" }\nSessions = { treat = "keep" }\n')
        r, rows, report = self.csv_run(text, cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(rows, [["Date", "Session source", "Sessions"],
                                ["2026-W40", "instagram", "12"],
                                ["2026-W40", "[url:client_01]", "3"]])
        self.assertEqual(report["parsing"]["preamble_lines_dropped"], 5)
        self.assertEqual(report["parsing"]["extra_cells_dropped"], 1)

    def test_small_cells(self):
        text = "week,item,orders,revenue\n2026-W44,Ember Latte,3,15.00\n2026-W44,Chai,40,200.00\n"
        cfg = ('[fields]\nweek = { treat = "keep" }\nitem = { treat = "redact" }\n'
               'orders = { treat = "keep" }\nrevenue = { treat = "keep" }\n'
               '[small_cells]\ncount = "orders"\nmeasures = ["orders", "revenue"]\nk = 5\n')
        r, rows, report = self.csv_run(text, cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(rows, [["week", "item", "orders", "revenue", "suppressed"],
                                ["2026-W44", "[product_01]", "", "", "1"],
                                ["2026-W44", "Chai", "40", "200.00", "0"]])
        self.assertEqual(report["fields"]["<small_cells>"]["suppressed_rows"], 1)

    def orders_csv(self):
        header = ("order_id,created_at,customer_name,customer_email,customer_phone,billing_address,"
                  "postal_code,location,item,quantity,gross_sales,discount,tip,staff,notes\n")
        rows = []
        for i in range(12):
            zip_ = "78702" if i < 10 else "60601"
            rows.append(f"A{i},2026-10-{i + 1:02d}T09:00:00-05:00,Pat Doe {i},p{i}@example.org,"
                        f"512-555-01{i:02d},\"{100 + i} Oak Ave\",{zip_},Juniper Kettle Eastside,"
                        f"Ember Latte,1,6.50,0,1.00,Rosa Delgado,call 512-555-0100 at 1208 E 6th St\n")
        return header + "".join(rows)

    def test_sales_example_k_fails(self):
        r, rows, report = self.csv_run(self.orders_csv(), (EXAMPLES / "sales_orders.toml").read_text())
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIsNone(rows)
        self.assertEqual(report["k_anonymity"]["groups_below_k"], 1)
        self.assertEqual(report["k_anonymity"]["smallest"][0], {"group": ["2026-10", "606"], "n": 2})

    def test_sales_example_passes_at_k2(self):
        cfg = (EXAMPLES / "sales_orders.toml").read_text().replace("k = 5\n", "k = 2\n", 1)
        r, rows, report = self.csv_run(self.orders_csv(), cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(rows[0], ["order_id", "created_at", "customer_email", "postal_code",
                                   "location", "item", "quantity", "gross_sales", "discount",
                                   "tip", "staff", "notes"])
        first = dict(zip(rows[0], rows[1]))
        self.assertEqual(first["created_at"], "2026-10")
        self.assertEqual(first["postal_code"], "787")
        self.assertEqual(first["location"], "[client_01] Eastside")
        self.assertEqual(first["item"], "[product_01]")
        self.assertEqual(first["staff"], "person_01")
        self.assertEqual(first["notes"], "call [phone] at [address]")
        self.assertRegex(first["customer_email"], r"^cust_[0-9a-f]{16}$")
        self.assertEqual(report["fields"]["staff"]["registered"], 12)


class TestCoarsen(unittest.TestCase):
    def c(self, value, **spec):
        return anonymize.coarsen(value, spec, None)

    def test_time_modes(self):
        ts = "2026-11-04T17:45:00+00:00"
        self.assertEqual(self.c(ts, to="date"), ("2026-11-04", True))
        self.assertEqual(self.c(ts, to="hour"), ("2026-11-04 17:00", True))
        self.assertEqual(self.c(ts, to="week"), ("2026-W45", True))
        self.assertEqual(self.c(ts, to="month"), ("2026-11", True))
        self.assertEqual(self.c(ts, to="year"), ("2026", True))
        self.assertEqual(self.c(ts, to="weekday"), ("Wed", True))
        self.assertEqual(self.c(ts, to="hour_of_day"), ("17", True))
        self.assertEqual(self.c(1762278300, to="date"), ("2025-11-04", True))
        self.assertEqual(self.c("20261104", to="month"), ("2026-11", True))
        self.assertEqual(self.c("not a date", to="date"), (None, False))
        tz = anonymize.ZoneInfo("America/Chicago")
        self.assertEqual(anonymize.coarsen("2026-11-05T03:00:00Z", {"to": "date"}, tz),
                         ("2026-11-04", True))

    def test_number_modes(self):
        edges = [10, 100, 1000]
        self.assertEqual(self.c(5, to="bins", edges=edges), ("<10", True))
        self.assertEqual(self.c("10", to="bins", edges=edges), ("10-100", True))
        self.assertEqual(self.c(999.9, to="bins", edges=edges), ("100-1000", True))
        self.assertEqual(self.c(1000, to="bins", edges=edges), (">=1000", True))
        self.assertEqual(self.c(4321, to="log10"), (1000, True))
        self.assertEqual(self.c(4321, to="sig", digits=2), (4300, True))
        self.assertEqual(self.c("1,234", to="sig"), (1200, True))
        self.assertEqual(self.c(0.04567, to="sig", digits=2), (0.046, True))
        self.assertEqual(self.c("n/a", to="log10"), (None, False))

    def test_text_modes(self):
        self.assertEqual(self.c("78702", to="prefix", n=3), ("787", True))
        m = {"Austin": "TX metro", "Round Rock": "TX metro"}
        self.assertEqual(self.c("Austin", to="map", map=m), ("TX metro", True))
        self.assertEqual(self.c("Marfa", to="map", map=m), ("other", True))
        self.assertEqual(self.c("", to="prefix", n=3), ("", True))


if __name__ == "__main__":
    unittest.main()
