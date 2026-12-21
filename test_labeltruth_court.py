import hashlib, json, pathlib, sys, types, unittest

# --- GenLayer stub -------------------------------------------------------
class UserError(Exception): pass
class _Return:
    def __init__(self, calldata): self.calldata = calldata
class _VM:
    UserError = UserError
    Return = _Return
    @staticmethod
    def run_nondet_unsafe(leader, validator):
        result = leader()
        assert validator(_Return(result)), "validator rejected leader"
        return result
class _Body:
    def __init__(self, body): self.body = body
PAGES = {}
LLM = {"verdict": "CONTRADICTED", "evidence_ids_used": ["ev-1", "ev-2"]}
class _Web:
    @staticmethod
    def get(url): return _Body(PAGES[url])
class _Nondet:
    web = _Web()
    @staticmethod
    def exec_prompt(prompt, response_format=None):
        return dict(LLM)
class _Public:
    write = staticmethod(lambda f: f)
    view = staticmethod(lambda f: f)
class _Message:
    sender_address = "0xaaa"
class _Gl:
    Contract = object
    vm = _VM()
    nondet = _Nondet()
    public = _Public()
    message = _Message()
    message_raw = {"datetime": "2026-12-21T09:30:00Z"}
gl = _Gl()
mod = types.ModuleType("genlayer")
mod.gl = gl
mod.TreeMap = dict
mod.u256 = int
mod.Address = str
mod.__all__ = ["gl", "TreeMap", "u256", "Address"]
sys.modules["genlayer"] = mod

import labeltruth_court as court

def manifest(**over):
    items = []
    for eid, role, party, url in [
        ("ev-1", "claim_listing", "0xaaa", "https://evidence.example.com/case-1/listing"),
        ("ev-2", "counter_evidence", "0xaaa", "https://evidence.example.com/case-1/lab")]:
        body = ("evidence " + role).encode()
        PAGES[url] = body
        item = {"evidence_id": eid, "role": role, "party_id": party, "case_id": "case-1",
                "sha256": hashlib.sha256(body).hexdigest(), "canonical_url": url}
        item.update(over.get(eid, {}))
        items.append(item)
    return json.dumps(items)

def open_case(c, manifest_json=None, **kw):
    args = dict(case_id="case-1", product_id="honey-7", product_sha256="a" * 64,
                claim_type="ORGANIC", challenger_id="0xaaa", seller_id="0xbbb",
                evidence_manifest_json=manifest_json or manifest(),
                challenger_statement_sha256="b" * 64,
                seller_statement_sha256="c" * 64)
    args.update(kw)
    return c.open_case(**args)

class LabelTruthTest(unittest.TestCase):
    def setUp(self):
        LLM.clear(); LLM.update({"verdict": "CONTRADICTED",
                                 "evidence_ids_used": ["ev-1", "ev-2"]})
        self.c = court.LabelTruthCourt(); self.c.cases = {}

    def test_open_and_adjudicate_categorical_only(self):
        open_case(self.c)
        decision = json.loads(self.c.adjudicate("case-1"))
        self.assertEqual(decision["verdict"], "CONTRADICTED")
        self.assertEqual(decision["claim_type"], "ORGANIC")
        self.assertEqual(decision["decided_at"], "2026-12-21T09:30:00Z")
        self.assertEqual(set(decision), {"case_id", "claim_type", "verdict",
                                         "evidence_ids_used", "evidence_root",
                                         "decided_at"})
        stored = self.c.get_case("case-1")
        for raw in ("evidence claim_listing", "rationale"):
            self.assertNotIn(raw, stored)
        self.assertIn("evidence_root", stored)

    def test_contract_source_has_no_numeric_outcome(self):
        src = pathlib.Path(court.__file__).read_text().lower()
        for token in ("bps", "share", "confidence"):
            self.assertNotIn(token, src)

    def test_extra_or_unknown_decision_fields_rejected_not_rewritten(self):
        for bad in ({"verdict": "CONTRADICTED", "evidence_ids_used": ["ev-1"],
                     "score": 90},
                    {"verdict": "CONTRADICTED", "evidence_ids_used": ["ev-1"],
                     "rationale": "RAW NARRATIVE MUST NOT PERSIST"},
                    {"verdict": "MOSTLY_TRUE", "evidence_ids_used": ["ev-1"]},
                    {"verdict": "contradicted", "evidence_ids_used": ["ev-1"]},
                    {"verdict": "CONTRADICTED"},
                    {"verdict": "CONTRADICTED", "evidence_ids_used": []},
                    {"verdict": "CONTRADICTED", "evidence_ids_used": ["ev-9"]},
                    {"verdict": "CONTRADICTED",
                     "evidence_ids_used": ["ev-1", "ev-1"]}):
            LLM.clear(); LLM.update(bad)
            c = court.LabelTruthCourt(); c.cases = {}
            open_case(c)
            with self.assertRaises(UserError, msg=str(bad)):
                c.adjudicate("case-1")
            record = json.loads(c.get_case("case-1"))
            self.assertEqual(record["status"], "OPEN")
            self.assertIsNone(record["decision"])

    def test_all_four_verdicts_accepted(self):
        for verdict in court.VERDICTS:
            LLM.clear(); LLM.update({"verdict": verdict,
                                     "evidence_ids_used": ["ev-1"]})
            c = court.LabelTruthCourt(); c.cases = {}
            open_case(c)
            self.assertEqual(json.loads(c.adjudicate("case-1"))["verdict"], verdict)

    def test_rejects_wrong_case_party_and_unknown_claim(self):
        for over in ({"ev-1": {"case_id": "other"}},
                     {"ev-1": {"party_id": "0xccc"}}):
            with self.assertRaises(UserError):
                open_case(self.c, manifest(**over))
        with self.assertRaises(UserError):
            open_case(self.c, claim_type="ALL_NATURAL")
        with self.assertRaises(UserError):
            open_case(self.c, seller_id="0xaaa")

    def test_rejects_duplicate_noncanonical_and_listing_only(self):
        dup = json.loads(manifest()); dup[1]["evidence_id"] = "ev-1"
        with self.assertRaises(UserError): open_case(self.c, json.dumps(dup))
        for bad in ("http://evidence.example.com/x", "https://Evidence.Example.com/x",
                    "https://evidence.example.com/x#frag",
                    "https://evidence.example.com/a/../x",
                    "https://evidence.example.com:8443/x"):
            with self.assertRaises(UserError):
                open_case(self.c, manifest(**{"ev-1": {"canonical_url": bad}}))
        listing_only = json.dumps([json.loads(manifest())[0]])
        with self.assertRaises(UserError):
            open_case(self.c, listing_only)

    def test_hash_mismatch_forces_insufficient(self):
        open_case(self.c)
        PAGES["https://evidence.example.com/case-1/lab"] = b"tampered"
        decision = json.loads(self.c.adjudicate("case-1"))
        self.assertEqual(decision["verdict"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(decision["evidence_ids_used"], [])

    def test_appeal_requires_new_bound_evidence_exactly_once(self):
        open_case(self.c); self.c.adjudicate("case-1")
        body = b"certificate"; url = "https://evidence.example.com/case-1/cert"
        PAGES[url] = body
        item = {"evidence_id": "ev-3", "role": "appeal", "party_id": "0xbbb",
                "case_id": "case-1",
                "sha256": hashlib.sha256(body).hexdigest(), "canonical_url": url}
        LLM.clear(); LLM.update({"verdict": "SUBSTANTIATED",
                                 "evidence_ids_used": ["ev-1", "ev-3"]})
        decision = json.loads(self.c.appeal("case-1", json.dumps([item]), "d" * 64))
        self.assertEqual(decision["verdict"], "SUBSTANTIATED")
        self.assertEqual(json.loads(self.c.get_case("case-1"))["status"], "FINAL")
        with self.assertRaises(UserError):
            self.c.appeal("case-1", json.dumps([item]), "d" * 64)

if __name__ == "__main__":
    unittest.main()
