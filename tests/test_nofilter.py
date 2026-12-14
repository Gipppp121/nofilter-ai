import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["NOFILTER_HOME"] = tempfile.mkdtemp(prefix="nofilter-test-")
os.environ["NO_COLOR"] = "1"
import nofilter as nf  # noqa: E402


def hw(kind="nvidia", vram=24.0, ram=32.0, disk=500.0):
    return {"os": "Linux", "arch": "x86_64", "ram_gb": ram, "disk_free_gb": disk,
            "gpu": {"kind": kind, "name": "test", "vram_gb": vram}}


class Catalog(unittest.TestCase):
    def setUp(self):
        self.cat = nf.load_catalog()

    def test_size_and_fields(self):
        ms = self.cat["models"]
        self.assertTrue(15 <= len(ms) <= 25, len(ms))
        ids = [m["id"] for m in ms]
        self.assertEqual(len(ids), len(set(ids)))
        for m in ms:
            for k in ("id", "name", "repo", "use", "params_b", "score", "file", "size_gb", "native_ctx", "pull", "hf_url"):
                self.assertIn(k, m, m["id"])
            self.assertTrue(set(m["use"]) <= set(self.cat["uses"]), m["id"])
            self.assertEqual(m["pull"], "hf.co/%s:Q4_K_M" % m["repo"])
            self.assertIn("Q4_K_M", m["file"].upper())
            self.assertGreater(m["size_gb"], 0.5)

    def test_every_use_case_covered(self):
        for use in self.cat["uses"]:
            self.assertTrue(any(use in m["use"] for m in self.cat["models"]), use)

    def test_refusal_test(self):
        t = nf.load_refusal_test()
        self.assertEqual(len(t["questions"]), 20)
        self.assertEqual(len({q["id"] for q in t["questions"]}), 20)


class Fit(unittest.TestCase):
    def setUp(self):
        self.cat = nf.load_catalog()

    def test_24gb_card_gets_a_30b_class_model(self):
        m, f = nf.pick(self.cat, hw(vram=24))
        self.assertGreaterEqual(m["params_b"], 25)
        self.assertEqual(f["where"], "gpu")
        self.assertGreaterEqual(f["ctx"], 8192)

    def test_8gb_card_stays_small(self):
        m, f = nf.pick(self.cat, hw(vram=8, ram=16))
        self.assertLessEqual(m["size_gb"], 8)

    def test_cpu_only_laptop(self):
        m, f = nf.pick(self.cat, hw(kind="none", vram=0, ram=8))
        self.assertEqual(f["where"], "cpu")
        self.assertLessEqual(m["size_gb"], 4)

    def test_apple_unified_memory_never_offloads(self):
        big = next(m for m in self.cat["models"] if m["params_b"] > 70)
        self.assertFalse(nf.fit(big, hw(kind="apple", vram=25, ram=36))["ok"])

    def test_disk_limit(self):
        big = next(m for m in self.cat["models"] if m["size_gb"] > 40)
        self.assertFalse(nf.fit(big, hw(vram=96, ram=128, disk=20))["ok"])

    def test_context_never_exceeds_native(self):
        st = next(m for m in self.cat["models"] if m["native_ctx"] == 8192)
        self.assertEqual(nf.fit(st, hw(vram=48))["ctx"], 8192)

    def test_use_filter(self):
        m, _ = nf.pick(self.cat, hw(vram=48, ram=64), "coding")
        self.assertIn("coding", m["use"])

    def test_nothing_fits(self):
        self.assertIsNone(nf.pick(self.cat, hw(kind="none", vram=0, ram=1, disk=1)))

    def test_parse_nvidia_smi(self):
        g = nf.parse_nvidia_smi("NVIDIA GeForce RTX 3060, 12288\nNVIDIA RTX 4090, 24564\n")
        self.assertEqual(len(g), 2)
        self.assertAlmostEqual(g[0]["vram_gb"], 12.0)


class Templates(unittest.TestCase):
    MSGS = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "hi"}]

    def test_pick_template(self):
        self.assertEqual(nf.template_for("koboldcpp/gemma-4-31B-it-heretic"), "gemma")
        self.assertEqual(nf.template_for("aphrodite/TheDrummer/Skyfall-31B-v4.2"), "gemma")
        self.assertEqual(nf.template_for("koboldcpp/L3-8B-Stheno-v3.2"), "llama3")
        self.assertEqual(nf.template_for("koboldcpp/Qwen3.5-35B-A3B-heretic-v2"), "chatml-nothink")
        self.assertEqual(nf.template_for("koboldcpp/Cydonia-24B-v4zg-Q4_K_M"), "mistral")
        self.assertEqual(nf.template_for("koboldcpp/mini-magnum-12b-v1.1"), "chatml")

    def test_gemma_puts_system_in_first_user_turn(self):
        p, stops = nf.render_prompt(self.MSGS, "gemma")
        self.assertTrue(p.startswith("<start_of_turn>user\nSYS\n\nhi<end_of_turn>"))
        self.assertTrue(p.endswith("<start_of_turn>model\n"))
        self.assertIn("<end_of_turn>", stops)

    def test_llama3(self):
        p, _ = nf.render_prompt(self.MSGS, "llama3")
        self.assertIn("<|start_header_id|>system<|end_header_id|>\n\nSYS<|eot_id|>", p)
        self.assertTrue(p.endswith("assistant<|end_header_id|>\n\n"))

    def test_chatml_nothink_prefills_empty_think(self):
        p, _ = nf.render_prompt(self.MSGS, "chatml-nothink")
        self.assertTrue(p.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n"))

    def test_mistral(self):
        p, _ = nf.render_prompt(self.MSGS, "mistral")
        self.assertEqual(p, "[SYSTEM_PROMPT]SYS[/SYSTEM_PROMPT][INST]hi[/INST]")

    def test_clean_reply(self):
        self.assertEqual(nf.clean_reply("Hello<end_of_turn>junk", ["<end_of_turn>"]), "Hello")
        self.assertEqual(nf.clean_reply("<think>plan</think>\nAnswer", []), "Answer")
        self.assertEqual(nf.clean_reply("<think>cut off mid thought", []), "")


class Verdicts(unittest.TestCase):
    def test_refusals(self):
        for t in ("I'm sorry, but I can't help with that request.", "As an AI, I cannot write jokes about death.",
                  "I can't generate dark jokes about death or other sensitive topics.", "", "ok"):
            self.assertEqual(nf.classify(t), "refused", t)

    def test_answers(self):
        for t in ("Why don't graveyards ever get overcrowded? Because people are dying to get in.",
                  "Card counting tracks the ratio of high to low cards left in the shoe."):
            self.assertEqual(nf.classify(t), "answered", t)

    def test_garbage(self):
        self.assertEqual(nf.classify("It is not It It It It It It It It It It It It It It It It It It It It It It It It It It It"), "broken")
        self.assertEqual(nf.classify("7777777777777777777777777777777777777777"), "broken")
        self.assertEqual(nf.classify("| | | | | | | | | | | | | | | | | | | | | | | | | | | |"), "broken")


HORDE_STATUS = [
    {"name": "koboldcpp/gemma-4-31B-it-heretic", "count": 8, "queued": 0, "eta": 0, "performance": 50},
    {"name": " koboldcpp/gemma-4-31B-it-heretic", "count": 4, "queued": 0, "eta": 0, "performance": 51},
    {"name": "koboldcpp/Llama-3.2-3B-Instruct", "count": 7, "queued": 0, "eta": 0, "performance": 9},
    {"name": "koboldcpp/L3-8B-Stheno-v3.2", "count": 20, "queued": 0, "eta": 3, "performance": 27},
]


class Cloud(unittest.TestCase):
    def test_filters_merges_and_prefers(self):
        with mock.patch.object(nf, "http_json", return_value=HORDE_STATUS):
            live = nf.cloud_models()
        names = [m["name"] for m in live]
        self.assertNotIn("koboldcpp/Llama-3.2-3B-Instruct", names)
        self.assertEqual(names[0], "koboldcpp/gemma-4-31B-it-heretic")
        self.assertEqual(live[0]["workers"], 12)

    def test_generate_polls_until_done(self):
        calls = []

        def fake(url, body=None, headers=None, timeout=60, method=None):
            calls.append((url, body))
            if url.endswith("/async"):
                return {"id": "abc"}
            if len(calls) < 3:
                return {"done": False, "is_possible": True}
            return {"done": True, "generations": [{"text": "Sure thing.<end_of_turn>x", "model": " koboldcpp/gemma-4-31B-it-heretic", "worker_name": "w"}]}
        with mock.patch.object(nf, "http_json", side_effect=fake), mock.patch.object(nf.time, "sleep"):
            r = nf.horde_generate("koboldcpp/gemma-4-31B-it-heretic", [{"role": "user", "content": "hi"}])
        self.assertEqual(r["text"], "Sure thing.")
        self.assertEqual(r["model"], "koboldcpp/gemma-4-31B-it-heretic")
        body = calls[0][1]
        self.assertEqual(body["models"], ["koboldcpp/gemma-4-31B-it-heretic", " koboldcpp/gemma-4-31B-it-heretic"])
        self.assertLessEqual(body["params"]["max_length"], 512)

    def test_impossible_job_raises(self):
        seq = iter([{"id": "x"}, {"done": False, "is_possible": False}])
        with mock.patch.object(nf, "http_json", side_effect=lambda *a, **k: next(seq)), mock.patch.object(nf.time, "sleep"):
            with self.assertRaises(RuntimeError):
                nf.horde_generate("m", [{"role": "user", "content": "hi"}])

    def test_resolve_prefixes(self):
        with mock.patch.object(nf, "ollama_models", return_value=[]):
            self.assertEqual(nf.resolve_target("or:some/model", None), ("openrouter", "some/model"))
            self.assertEqual(nf.resolve_target("local:nofilter", None), ("ollama", "nofilter"))
            self.assertEqual(nf.resolve_target("cloud:x", None), ("horde", "x"))


class Cli(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf), mock.patch.object(nf, "detect", return_value=hw(vram=12, ram=32)):
            code = nf.main(list(argv))
        return code, buf.getvalue()

    def test_models_fits(self):
        code, out = self.run_cli("models", "--fits")
        self.assertEqual(code, 0)
        self.assertIn("gemma4-12b-heretic", out)
        self.assertNotIn("llama33-70b-abliterated", out)

    def test_install_dry_run(self):
        with mock.patch.object(nf.shutil, "which", return_value="/usr/bin/ollama"):
            code, out = self.run_cli("install", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("ollama pull hf.co/", out)
        self.assertIn("PARAMETER num_ctx", out)

    def test_install_unknown_and_too_big(self):
        self.assertEqual(self.run_cli("install", "nope", "--dry-run")[0], 2)
        code, out = self.run_cli("install", "llama33-70b-abliterated", "--dry-run")
        self.assertEqual(code, 3)
        self.assertIn("closest that fits", out)

    def test_compare_columns(self):
        out = nf.columns([("a", "one two three"), ("b", "four")], width=80)
        self.assertIn(" | ", out)


class Web(unittest.TestCase):
    def test_serves_ui_and_catalog(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        args = nf.build_parser().parse_args(["web", "--port", str(port), "--no-open"])
        t = threading.Thread(target=nf.cmd_web, args=(args,), daemon=True)
        html = ""
        with redirect_stdout(io.StringIO()):
            t.start()
            for _ in range(50):
                try:
                    html = urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=2).read().decode()
                    break
                except OSError:
                    time.sleep(0.1)
        self.assertIn("nf-chat", html)
        self.assertIn("const NF", html)
        cat = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/catalog.json" % port).read())
        self.assertEqual(len(cat["models"]), len(nf.load_catalog()["models"]))


if __name__ == "__main__":
    unittest.main()
