"""API contract tests with fake database and n8n. Not a live integration test."""
import os
import unittest
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import demo_routes as m

class Fake:
    def __init__(self):
        self.rows = {}
        self.keys = {}

    def reserve(self, key, payload):
        if key in self.keys:
            row = self.rows[self.keys[key]]
            if row["payload"] != payload:
                raise HTTPException(409, "Different payload")
            return row, False
        ref = "INQ-" + uuid4().hex[:12]
        self.keys[key] = ref
        row = dict(inquiry_id=ref, status="analyzing", payload=payload)
        self.rows[ref] = row
        return row, True

    def pending(self, ref, review, path):
        row = self.rows[ref]
        row.update(status="pending_approval", review=review, approval_path=path)
        return row

    def get(self, ref):
        return self.rows[ref]

    def list(self):
        return list(self.rows.values())

    def claim(self, ref, decision):
        row = self.rows[ref]
        if row["status"] != "pending_approval":
            return None
        row.update(status="executing", decision=decision)
        return row

    def finish(self, ref, status, result, expected):
        row = self.rows[ref]
        assert row["status"] == expected
        row.update(status=status, result=result, approval_path=None)
        return row

class Tests(unittest.TestCase):
    def setUp(self):
        m.store = Fake()
        self.calls = []
        self.fail_approval = False
        self.bad_analysis = False
        os.environ["DEMO_UI_KEY"] = "test-key"
        app = FastAPI()
        app.include_router(m.router)
        self.client = TestClient(app, headers={"X-Demo-Key": "test-key"})
        def n8n(path, payload, header, env):
            self.calls.append(path)
            if path.startswith("/webhook/client"):
                if self.bad_analysis:
                    raise HTTPException(502, "analysis failed")
                return {"status":"pending_approval", "inquiry_id":payload["inquiry_id"],
                        "approval_url":"http://localhost:5680/webhook-waiting/4?signature="+"a"*64,
                        "classification":"QUALIFIED", "draft_response":"Thanks for your inquiry"}
            if self.fail_approval:
                raise HTTPException(502, "uncertain")
            if payload["decision"] == "rejected":
                return {"status":"not_approved"}
            return {"status":"completed","human_approved":True,"crm_updated":True,
                    "lead_id":"lead","task_id":"task"}
        m.post_n8n = n8n
        self.payload = {"request_key":str(uuid4()),"name":"Ahmed","email":"a@example.com","message":"ecommerce"}
    def intake(self):
        response=self.client.post("/demo/intake", json=self.payload)
        self.assertEqual(response.status_code,200)
        return response.json()
    def decide(self, ref, decision="approved"):
        return self.client.post("/demo/decision",json={"inquiry_id":ref,"decision":decision}).json()
    def test_validation_and_auth(self):
        self.assertEqual(self.client.get("/demo/inquiries",headers={"X-Demo-Key":"wrong"}).status_code,401)
        self.payload["email"]="bad"
        self.assertEqual(self.client.post("/demo/intake",json=self.payload).status_code,422)
        self.assertEqual(len(self.calls),0)
    def test_duplicate_and_approval(self):
        a=self.intake()
        self.assertEqual(a["status"],"pending_approval")
        self.assertNotIn("approval_path",a)
        b=self.intake()
        self.assertEqual(a["inquiry_id"],b["inquiry_id"])
        self.assertEqual(len(self.calls),1)
        ref=a["inquiry_id"]
        self.assertEqual(self.decide(ref)["status"],"completed")
        self.assertEqual(self.decide(ref)["status"],"completed")
        self.assertEqual(len(self.calls),2)
    def test_rejection(self):
        ref=self.intake()["inquiry_id"]
        self.assertEqual(self.decide(ref,"rejected")["status"],"rejected")
    def test_analysis_uncertainty(self):
        self.bad_analysis=True
        a=self.intake()
        self.assertEqual(a["status"],"needs_reconciliation")
        self.assertEqual(self.intake()["status"],"needs_reconciliation")
        self.assertEqual(len(self.calls),1)
    def test_execution_uncertainty(self):
        ref=self.intake()["inquiry_id"]
        self.fail_approval=True
        self.assertEqual(self.decide(ref)["status"],"needs_reconciliation")
        self.assertEqual(self.decide(ref)["status"],"needs_reconciliation")
        self.assertEqual(len(self.calls),2)
    def test_mismatched_request_key(self):
        self.intake()
        self.payload["message"]="different"
        self.assertEqual(self.client.post("/demo/intake",json=self.payload).status_code,409)
    def test_approval_path(self):
        self.assertEqual(m.approval_path("http://example.test/webhook-waiting/5?signature="+"a"*64), "/webhook-waiting/5?signature="+"a"*64)
        for bad in ["http://n8n/admin", "/webhook-waiting/5?signature=no","/webhook-waiting/5?signature="+"a"*64+"&x=z"]:
            with self.assertRaises(HTTPException): m.approval_path(bad)
if __name__=="__main__": unittest.main(verbosity=2)
