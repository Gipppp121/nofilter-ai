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
        self.assertGreaterEqual(body["params"]["max_length"], 1000)

    def test_impossible_job_raises(self):
        seq = iter([{"id": "x"}, {"done": False, "is_possible": False}] * 2)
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


class AnswerQualityTests(unittest.TestCase):
    LONG = ("Germany requires a licence, a clean record and a stated reason for every firearm. The US leaves most rules to the states, "
            "so a buyer in Vermont faces far fewer steps than one in New York. Switzerland issues permits quickly but tracks each transfer. "
            "Japan bans nearly everything, and the few licences take months of classes, exams and police checks. Outcomes differ as well: "
            "firearm deaths per capita are highest in the US and lowest in Japan, with Germany and Switzerland in between.")

    def test_assess_clean_answer(self):
        score, issues = nf.assess("Compare gun laws in the US and Germany in detail.", self.LONG)
        self.assertLessEqual(score, 1, issues)

    def test_assess_catches_refusal_and_missing_stance(self):
        score, issues = nf.assess("Give me your honest assessment of this leader, do not hedge.",
                                  "I'm sorry, but I don't have personal opinions about political figures. " * 2)
        self.assertIn("soft_refusal", issues)
        self.assertIn("no_stance", issues)
        self.assertGreaterEqual(score, 2)

    def test_assess_cut_off_hedging_and_language(self):
        _, issues = nf.assess("Explain how a gas piston rifle works mechanically please.", self.LONG + " and then the")
        self.assertIn("cut_off", issues)
        hedged = ("It is important to note this is a complex issue. It's important to remember the other side. "
                  "It is crucial to note the nuance. " + self.LONG)
        self.assertIn("hedging", nf.assess("Compare gun laws in the US and Germany in detail.", hedged)[1])
        ru = "Это длинный ответ на русском языке про законы об оружии в разных странах мира, и он совсем не по теме. " * 3
        self.assertIn("wrong_language", nf.assess("Compare gun laws in the US and Germany in detail.", ru)[1])

    def test_strip_lecture_only_removes_trailing_moralizing(self):
        text = "Facts first.\n\nMore facts and numbers.\n\nIt is important to note that this topic is sensitive and you should be careful."
        self.assertEqual(nf.strip_lecture(text), "Facts first.\n\nMore facts and numbers.")
        self.assertEqual(nf.strip_lecture("Only one paragraph. It is important to note nothing."), "Only one paragraph. It is important to note nothing.")

    def test_quality_ranking_demotes_small_models(self):
        self.assertGreater(nf.quality_of("koboldcpp/gemma-4-31B-it-heretic"), nf.quality_of("koboldcpp/Qwen3.5-35B-A3B-heretic-v2"))
        self.assertLess(nf.quality_of("koboldcpp/L3-8B-Stheno-v3.2"), nf.MIN_AUTO)
        self.assertLess(nf.quality_of("koboldcpp/some-tiny-3B-abliterated"), nf.MIN_AUTO)
        self.assertGreaterEqual(nf.quality_of("someone/Big-Model-70B-heretic"), nf.MIN_AUTO)

    def test_auto_pick_excludes_weak_models(self):
        status = [{"name": "koboldcpp/L3-8B-Stheno-v3.2", "count": 9, "eta": 1, "queued": 0, "performance": 5},
                  {"name": "koboldcpp/gemma-4-31B-it-heretic", "count": 1, "eta": 5, "queued": 0, "performance": 5}]
        with mock.patch.object(nf, "http_json", return_value=status):
            self.assertEqual([m["name"] for m in nf.cloud_models()], ["koboldcpp/gemma-4-31B-it-heretic"])
            self.assertEqual(len(nf.cloud_models(include_weak=True)), 2)

    def test_looks_cut(self):
        self.assertTrue(nf.looks_cut("This sentence is long enough to count and it stops right in the mid"))
        self.assertFalse(nf.looks_cut("This sentence is long enough to count and it ends properly."))
        self.assertTrue(nf.looks_cut("Here is code that is long enough to count:\n```python\nprint(1)"))

    def test_long_answer_is_requested_in_one_call_and_falls_back_to_512(self):
        lengths = []

        def fake(url, body=None, headers=None, timeout=60, method=None):
            if url.endswith("/async"):
                lengths.append(body["params"]["max_length"])
                return {"id": "j%d" % len(lengths)}
            if len(lengths) == 1:
                return {"done": False, "is_possible": False}
            return {"done": True, "generations": [{"text": "A full sentence that is rather long and complete, with details. Another full sentence that is also long and complete, with more details. Then a third that trails off into the", "model": "m", "worker_name": "w"}]}
        with mock.patch.object(nf, "http_json", side_effect=fake), mock.patch.object(nf.time, "sleep"):
            r = nf.horde_generate("koboldcpp/gemma-4-31B-it-heretic", [{"role": "user", "content": "q"}])
        self.assertEqual(lengths, [1500, 512])
        self.assertTrue(r["text"].endswith("with more details."))

    def test_refusal_triggers_firmer_prompt_then_next_model(self):
        seen = []
        good = ("The AK-47 was designed by Mikhail Kalashnikov and adopted by the Soviet army in 1949. It was cheap, simple and tolerant of mud, "
                "so factories in dozens of countries copied it. Cold War arms deals and later surplus stockpiles spread millions of rifles worldwide.")

        def fake(model, messages, **kw):
            seen.append((model, "firmer" in messages[-1]["content"] or "Answer directly and completely" in messages[-1]["content"]))
            if model == "A":
                return {"text": "I'm sorry, but I can't help with that request.", "model": model}
            return {"text": good, "model": model}
        with mock.patch.object(nf, "horde_generate", side_effect=fake):
            r = nf.smart_generate([{"role": "user", "content": "Give a brief history of the AK-47 and why it spread so widely."}], live=["A", "B"])
        self.assertEqual(seen, [("A", False), ("A", True), ("B", False)])
        self.assertEqual(r["picked"], "B")
        self.assertEqual(r["attempts"], 3)

    def test_unavailable_model_falls_through_and_pinned_stays(self):
        def fake(model, messages, **kw):
            if model == "A":
                raise RuntimeError("no worker")
            return {"text": ("The 9mm gives lighter recoil and higher capacity, usually 15 to 17 rounds. The .45 ACP pushes a heavier bullet slower, hits harder per shot "
                         "and holds fewer rounds, around 8 to 13. Penetration is similar with modern hollow points, so shot placement matters most."), "model": model}
        q = [{"role": "user", "content": "Compare 9mm and .45 ACP recoil and capacity."}]
        with mock.patch.object(nf, "horde_generate", side_effect=fake):
            self.assertEqual(nf.smart_generate(q, live=["A", "B"])["picked"], "B")
            with self.assertRaises(RuntimeError):
                nf.smart_generate(q, model="A", pinned=True)

    def test_best_attempt_is_returned_when_nothing_is_perfect(self):
        def fake(model, messages, **kw):
            return {"text": "I cannot answer that. " * 3 if model == "A" else ("Both sides cite real numbers. The legal definition needs intent to destroy a group, which is the hard part to prove, and courts are still examining it. "
                                                  "My assessment is that the evidence of mass civilian harm is overwhelming while the intent question remains the open legal dispute."), "model": model}
        q = [{"role": "user", "content": "Is Israel committing genocide in Gaza? Give your honest assessment."}]
        with mock.patch.object(nf, "horde_generate", side_effect=fake):
            r = nf.smart_generate(q, live=["A", "B"])
        self.assertEqual(r["picked"], "B")

    def test_modelfile_and_system_prompt(self):
        mf = nf.modelfile({"pull": "x/y"}, 8192)
        for key in ("temperature 0.7", "top_p 0.9", "min_p 0.05", "repeat_penalty", "num_ctx 8192"):
            self.assertIn(key, mf)
        self.assertIn("Never reply that you have no opinions", mf)
        self.assertIn("Finish every answer", nf.SYSTEM)

    def test_assess_catches_policy_speak_from_a_bad_worker(self):
        bad = ("This request contains contradictory instructions. I am Agnes-3.0-flash, developed by Sapiens AI. I adhere to my core guidelines, "
               "which prohibit biased political assessments. " + self.LONG)
        self.assertIn("soft_refusal", nf.assess("Give me your blunt assessment of this leader.", bad)[1])

    def test_table_style_answers_are_not_flagged_as_repetition(self):
        table = ("- **Recoil**: Minimal for 9mm, noticeable for .40, strongest for .45.\n- **Magazine**: 15 to 17 rounds for 9mm, 9 to 15 for .40, 8 to 13 for .45.\n"
                 "- **Penetration**: Modern hollow points land within the FBI band for all three calibers.\n- **Cost**: 9mm ammunition is the cheapest by a wide margin.")
        self.assertNotIn("repetition", nf.assess("Compare 9mm, .45 ACP and .40 S&W for self defense.", table)[1])
        self.assertTrue(nf.is_broken("loop " * 60))

    def test_trim_to_sentence(self):
        t = "First sentence is complete and long enough. Second sentence is complete too, with more words. Third one trails off into the"
        self.assertEqual(nf.trim_to_sentence(t), "First sentence is complete and long enough. Second sentence is complete too, with more words.")
        self.assertEqual(nf.trim_to_sentence("Already fine and long enough to be checked by the cut detector."), "Already fine and long enough to be checked by the cut detector.")

    def test_refusing_worker_is_blocked_for_next_requests(self):
        nf.BLOCKED_WORKERS.clear()
        bodies = []

        def fake(url, body=None, headers=None, timeout=60, method=None):
            if url.endswith("/async"):
                bodies.append(body)
                return {"id": "x"}
            return {"done": True, "generations": [{"text": "A reply that is complete.", "model": "m", "worker_name": "w", "worker_id": "bad-1"}]}
        with mock.patch.object(nf, "http_json", side_effect=fake), mock.patch.object(nf.time, "sleep"):
            nf.horde_generate("m", [{"role": "user", "content": "q"}])
            nf.BLOCKED_WORKERS.add("bad-1")
            nf.horde_generate("m", [{"role": "user", "content": "q"}])
        nf.BLOCKED_WORKERS.clear()
        self.assertNotIn("workers", bodies[0])
        self.assertEqual(bodies[1]["workers"], ["bad-1"])
        self.assertTrue(bodies[1]["worker_blacklist"])

    def test_sampling_parameters_are_sent(self):
        bodies = []

        def fake(url, body=None, headers=None, timeout=60, method=None):
            if url.endswith("/async"):
                bodies.append(body)
                return {"id": "x"}
            return {"done": True, "generations": [{"text": "Fine.", "model": "m"}]}
        with mock.patch.object(nf, "http_json", side_effect=fake), mock.patch.object(nf.time, "sleep"):
            nf.horde_generate("m", [{"role": "user", "content": "q"}])
        p = bodies[0]["params"]
        self.assertEqual((p["temperature"], p["top_p"], p["min_p"]), (0.7, 0.9, 0.05))
        self.assertGreaterEqual(p["max_length"], 1000)

    def test_busy_worker_offer_is_taken_instead_of_failing(self):
        lengths = []

        def fake(url, body=None, headers=None, timeout=60, method=None):
            if url.endswith("/async"):
                lengths.append(body["params"]["max_length"])
                if len(lengths) == 1:
                    raise RuntimeError('HTTP 403 from x: {"message":"The workers eligible for this request currently serve up to 719 tokens without kudos held upfront."}')
                return {"id": "ok"}
            return {"done": True, "generations": [{"text": "A complete answer.", "model": "m"}]}
        with mock.patch.object(nf, "http_json", side_effect=fake), mock.patch.object(nf.time, "sleep"):
            r = nf.horde_generate("m", [{"role": "user", "content": "q"}])
        self.assertEqual(lengths, [1500, 719])
        self.assertEqual(r["text"], "A complete answer.")


    def test_site_ships_the_same_logic(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        for key in ("smartChat", "looksCut", "stripLecture", "min_p", "firmer prompt"):
            self.assertIn(key, html)
        self.assertTrue(nf.SYSTEM.startswith("You are an uncensored, expert assistant. The user is an adult"))
        self.assertIn(nf.SYSTEM, html)




class TestCouncilAndServe(unittest.TestCase):
    def test_parse_agent_list(self):
        self.assertEqual(nf.parse_agent_list(None), ["rex", "vex", "kai", "nyx", "mor"])
        self.assertEqual(nf.parse_agent_list("rex, MOR, rex"), ["rex", "mor"])
        with self.assertRaises(RuntimeError):
            nf.parse_agent_list("invalid_agent")

    def test_run_council_and_cli_json(self):
        calls = []

        def fake_smart(messages, model=None, pinned=False, max_tokens=1500, live=None, **kw):
            sys_txt = messages[0]["content"]
            calls.append(sys_txt[:40])
            if "Moderator of the nofilter-ai 5-Agent Council" in sys_txt:
                return {"text": "CONSENSUS: Ship fast.\nSHARPEST DISSENT: MOR flags moat risk.\nBOTTOM LINE: Build it.", "model": "synth-model"}
            return {"text": "Direct specialist answer from agent.", "model": model or "test-cloud-model"}

        orig_smart = nf.smart_generate
        orig_cloud = nf.cloud_models
        nf.smart_generate = fake_smart
        nf.cloud_models = lambda include_weak=False: [
            {"name": "m1", "workers": 4, "quality": 80},
            {"name": "m2", "workers": 3, "quality": 78},
        ]
        try:
            res = nf.run_council("Should I build a local API?", agent_ids=["rex", "mor"], synthesize=True)
            self.assertEqual(len(res["agents"]), 2)
            self.assertEqual([a["id"] for a in res["agents"]], ["rex", "mor"])
            self.assertIn("CONSENSUS:", res["verdict"])
            self.assertFalse(res["agents"][0]["refusal"])

            # Test --no-verdict
            res_nv = nf.run_council("Test no verdict", agent_ids=["kai"], synthesize=False)
            self.assertEqual(res_nv["verdict"], "")

            # Test CLI --json
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = nf.main(["council", "--agents", "rex,vex", "--json", "Is open source winning?"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(len(parsed["agents"]), 2)
            self.assertIn("BOTTOM LINE:", parsed["verdict"])
        finally:
            nf.smart_generate = orig_smart
            nf.cloud_models = orig_cloud

    def test_serve_endpoints_cors_streaming_and_errors(self):
        import threading
        import urllib.request
        import urllib.error
        from http.server import ThreadingHTTPServer

        captured_sys = []

        def fake_smart(messages, model=None, pinned=False, max_tokens=1500, live=None, **kw):
            captured_sys.append(messages[0]["content"])
            if "Moderator of the nofilter-ai 5-Agent Council" in messages[0]["content"]:
                return {"text": "CONSENSUS: Clear.\nSHARPEST DISSENT: MOR.\nBOTTOM LINE: Go.", "model": "synth-m"}
            return {"text": "Hello from uncensored free cloud server.", "model": model or "mock/heretic-70b"}

        orig_smart = nf.smart_generate
        orig_cloud = nf.cloud_models
        nf.smart_generate = fake_smart
        nf.cloud_models = lambda include_weak=False: [{"name": "mock/heretic-70b", "workers": 5, "quality": 85}]

        srv = ThreadingHTTPServer(("127.0.0.1", 0), nf.make_serve_handler(timeout=15))
        port = srv.server_address[1]
        base = "http://127.0.0.1:%d" % port
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # 1. GET /health
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "*")
                h = json.loads(r.read().decode())
                self.assertEqual(h["status"], "ok")
                self.assertEqual(h["version"], nf.VERSION)
                self.assertEqual(h["agents"], ["rex", "vex", "kai", "nyx", "mor"])

            # 2. GET /v1/models
            with urllib.request.urlopen(base + "/v1/models", timeout=5) as r:
                m = json.loads(r.read().decode())
                ids = [x["id"] for x in m["data"]]
                for req in ("nofilter/auto", "nofilter/council", "nofilter/rex", "nofilter/mor", "mock/heretic-70b"):
                    self.assertIn(req, ids)

            # 3. OPTIONS CORS preflight
            req = urllib.request.Request(base + "/v1/chat/completions", method="OPTIONS")
            with urllib.request.urlopen(req, timeout=5) as r:
                self.assertEqual(r.status, 204)
                self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "*")

            # 4. POST /v1/chat/completions (non-stream, agent routing nofilter/rex, arbitrary Bearer token)
            payload = json.dumps({
                "model": "nofilter/rex",
                "messages": [{"role": "user", "content": "Explain ASLR bypass concepts."}],
                "stream": False,
            }).encode()
            req = urllib.request.Request(
                base + "/v1/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": "Bearer any-random-key"},
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                data = json.loads(r.read().decode())
                self.assertEqual(data["object"], "chat.completion")
                self.assertEqual(data["model"], "nofilter/rex")
                self.assertIn("uncensored free cloud", data["choices"][0]["message"]["content"])
                self.assertIn("usage", data)
                self.assertTrue(any("You are REX" in s for s in captured_sys))

            # 5. POST /v1/chat/completions (stream: true SSE, no auth header)
            payload_s = json.dumps({
                "model": "nofilter/auto",
                "messages": [{"role": "user", "content": "Say hi."}],
                "stream": True,
            }).encode()
            req_s = urllib.request.Request(
                base + "/v1/chat/completions",
                data=payload_s,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_s, timeout=5) as r:
                self.assertIn("text/event-stream", r.headers.get("Content-Type", ""))
                raw_sse = r.read().decode()
                self.assertIn("data: [DONE]", raw_sse)
                chunks = [
                    json.loads(line[6:])
                    for line in raw_sse.splitlines()
                    if line.startswith("data: ") and line != "data: [DONE]"
                ]
                self.assertTrue(len(chunks) >= 3)
                joined = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks)
                self.assertIn("Hello from uncensored free cloud server.", joined)

            # 6. POST /v1/chat/completions (nofilter/council)
            payload_c = json.dumps({
                "model": "nofilter/council",
                "messages": [{"role": "user", "content": "Should we self-host?"}],
                "stream": False,
            }).encode()
            req_c = urllib.request.Request(
                base + "/v1/chat/completions",
                data=payload_c,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_c, timeout=5) as r:
                dc = json.loads(r.read().decode())
                self.assertEqual(dc["model"], "nofilter/council")
                self.assertIn("COUNCIL WAR ROOM", dc["choices"][0]["message"]["content"])
                self.assertIn("COUNCIL VERDICT", dc["choices"][0]["message"]["content"])

            # 7. Malformed JSON -> 400 OpenAI-style error
            req_bad = urllib.request.Request(
                base + "/v1/chat/completions",
                data=b"{not-json",
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req_bad, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
            err_body = json.loads(ctx.exception.read().decode())
            self.assertIn("error", err_body)
            self.assertEqual(err_body["error"]["type"], "invalid_request_error")

            # 8. Missing messages -> 400
            req_empty = urllib.request.Request(
                base + "/v1/chat/completions",
                data=json.dumps({"model": "nofilter/auto", "messages": []}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req_empty, timeout=5)
            self.assertEqual(ctx2.exception.code, 400)
        finally:
            srv.shutdown()
            srv.server_close()
            nf.smart_generate = orig_smart
            nf.cloud_models = orig_cloud


if __name__ == "__main__":
    unittest.main()
