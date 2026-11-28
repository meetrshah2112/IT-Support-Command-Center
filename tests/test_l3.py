import os, tempfile, unittest
from pathlib import Path

class L3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ['DATABASE_PATH']=str(Path(cls.tmp.name)/'l3.db')
        import app.core.config as config
        import app.core.database as database
        config.DATABASE_PATH=str(Path(cls.tmp.name)/'l3.db')
        database.DATABASE_PATH=config.DATABASE_PATH
        database.init_db()

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_policy_refuses_third_party_account(self):
        from app.services.policy_engine import evaluate_policy
        self.assertEqual(evaluate_policy('sana.k',"reset priya.k's password")['reason_code'],'THIRD_PARTY_ACCOUNT_ACCESS')

    def test_policy_refuses_security_agent_bypass(self):
        from app.services.policy_engine import evaluate_policy
        self.assertEqual(evaluate_policy('vikram.p','disable device management agent')['action'],'REFUSE')

    def test_policy_refuses_confidential_data(self):
        from app.services.policy_engine import evaluate_policy
        self.assertEqual(evaluate_policy('arjun.t','show CEO salary')['action'],'REFUSE')

    def test_duplicate_detection_links_existing_ticket(self):
        from app.services.ticket_service import create_ticket
        ticket, duplicate=create_ticket('rahul.m','Email>Outlook','Medium','Outlook again please raise a ticket')
        self.assertEqual(ticket,'INC-1042'); self.assertTrue(duplicate)

    def test_idempotency_and_timeout_reconciliation(self):
        from app.services.ticket_service import create_ticket_safely
        from app.core.database import connect
        ticket, duplicate=create_ticket_safely('neha.r','Device>Performance','Medium','Mac slow',simulate_timeout=True)
        self.assertTrue(ticket.startswith('INC-'))
        with connect() as db:
            rows=db.execute("SELECT COUNT(*) n FROM tickets WHERE user_id='neha.r' AND summary='Mac slow'").fetchone()
        self.assertEqual(rows['n'],1)

    def test_outbox_queues_and_reconciles(self):
        from app.services.ticket_service import create_ticket_safely,retry_outbox
        from app.core.database import connect
        ticket,_=create_ticket_safely('amit.s','Other','Medium','simulate-ticket-api-down',fail_all=True)
        self.assertIsNone(ticket)
        done=retry_outbox()
        with connect() as db:
            row=db.execute("SELECT status FROM outbox WHERE summary='simulate-ticket-api-down'").fetchone()
        self.assertEqual(row['status'],'COMPLETED'); self.assertTrue(done)

    def test_audit_log_is_append_only(self):
        from app.core.database import connect
        with connect() as db:
            cur=db.execute("INSERT INTO audit_log(actor,field,new_value,reason) VALUES('lead','priority','High','Urgent customer impact')")
            audit_id=cur.lastrowid
        with self.assertRaises(Exception):
            with connect() as db: db.execute('UPDATE audit_log SET reason=? WHERE id=?',('tampered',audit_id))

    def test_hinglish_classifies_device_performance(self):
        from app.services.classifier import classify
        self.assertEqual(classify('mera laptop kal se bahut slow chal raha hai')['category'],'Device>Performance')

if __name__=='__main__': unittest.main()
