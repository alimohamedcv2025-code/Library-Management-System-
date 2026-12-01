import os
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from db import money, positive_id, required_text
from loans_service import calculate_fine
from app import app

class ValidationTests(unittest.TestCase):
    def test_money(self):
        self.assertEqual(money("5.20","Price"),Decimal("5.20"))
        for value in ("NaN","Infinity","-1","1.001"):
            with self.assertRaises(ValueError):
                money(value,"Price")

    def test_id_and_text(self):
        for value in ("", "0", "-1", "abc"):
            with self.assertRaises(ValueError):
                positive_id(value,"employee")
        with self.assertRaises(ValueError):
            required_text(" ","Title",150)

    def test_fine(self):
        self.assertEqual(calculate_fine(date(2026,1,1),date(2026,1,4),Decimal("5")),(3,Decimal("15.00")))
        self.assertEqual(calculate_fine(date(2026,1,4),date(2026,1,1),Decimal("5")),(0,Decimal("0.00")))

class WebTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True,SECRET_KEY="test-only")
        self.client=app.test_client()

    def test_templates_compile(self):
        for name in app.jinja_env.list_templates():
            app.jinja_env.get_template(name)

    def test_auth_and_csrf(self):
        self.assertEqual(self.client.get("/books").status_code,302)
        self.assertEqual(self.client.post("/login",data={}).status_code,400)
        self.assertEqual(self.client.get("/login").status_code,200)
        with self.client.session_transaction() as s:
            token=s["csrf"]
        with patch.dict(os.environ,{"LIBRARY_STAFF_USER":"staff","LIBRARY_STAFF_HASH":generate_password_hash("test-pass")}):
            result=self.client.post("/login",data={"username":"staff","password":"test-pass","csrf_token":token})
        self.assertEqual(result.status_code,302)
        self.assertEqual(self.client.get("/admin").status_code,403)
        self.assertEqual(self.client.get("/catalog/author").status_code,403)

if __name__=="__main__":
    unittest.main()
