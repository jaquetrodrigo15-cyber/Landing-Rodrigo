import json, os, re, tempfile, unittest
from unittest.mock import patch, MagicMock
from server import app
import monti


class MontiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, CRM_DB=os.path.join(tmp.name, "test.sqlite"),
                         CRM_PASSWORD="test", GEMINI_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        self.c = app.test_client()
        self.auth = ("admin","test")
        panel = self.c.get("/crm/monti", auth=self.auth).text
        self.data = dict(monti.DEFAULT, token=re.search('name="token" value="(.*?)"',panel)[1],
                         faq="Prueba | Hola", question="Prueba")

    def test_publish(self):
        url = "/crm/monti"
        self.assertEqual(self.c.get(url).status_code,401)
        self.assertEqual(self.c.post(url, auth=self.auth).status_code,403)
        def send(action):
            return self.c.post(url,auth=self.auth,data=dict(self.data,action=action)).json
        self.assertEqual(send("test")["reply"],"Hola")
        send("save")
        self.assertNotIn("Prueba",self.c.get("/api/chat").json["questions"])
        send("publish")
        self.assertEqual(self.c.post("/api/chat",json={"message":"prueba"}).json["reply"],"Hola")

    def test_consent(self):
        for consent in ("no","yes"):
            payload = dict(nombre="Test",email="test@example.com",mensaje="Hola",
                           conversation="chat-"+consent,consent=consent)
            with patch("server.GMAIL_PASSWORD",""):
                self.assertEqual(self.c.post("/api/contact",json=payload).status_code,200)
        html = self.c.get("/crm",auth=self.auth).text
        self.assertIn("chat-yes",html)
        self.assertNotIn("chat-no",html)

    @patch("urllib.request.urlopen")
    def test_gemini(self, mock):
        os.environ["GEMINI_API_KEY"]="mock"
        response = {"candidates":[{"content":{"parts":[{"text":"Respuesta"}]}}]}
        mock.return_value.__enter__.return_value.read.return_value=json.dumps(response).encode()
        result=self.c.post("/api/chat",json={"message":"otra","history":["A","B"]})
        self.assertEqual(result.json["reply"],"Respuesta")
        req=mock.call_args.args[0]
        self.assertEqual(len(json.loads(req.data)["contents"]),3)
        self.assertIn(monti.DEFAULT["knowledge"],json.loads(req.data)["systemInstruction"]["parts"][0]["text"])
        mock.side_effect=TimeoutError()
        self.assertEqual(self.c.post("/api/chat",json={"message":"otra"}).json["source"],"Gemini sin conexión")


    def test_security_headers(self):
        page = self.c.get("/")
        nonce = re.search('nonce="([^"]+)"', page.text)[1]
        self.assertIn("nonce-"+nonce, page.headers["Content-Security-Policy"])
        self.assertNotIn(nonce, self.c.get("/").text)
        self.assertEqual(page.headers["X-Frame-Options"], "DENY")
        self.assertEqual(self.c.get("/crm", auth=self.auth).headers["Cache-Control"], "no-store")

    def test_limits(self):
        with patch.dict(monti.hits, {}, clear=True), patch("server.GMAIL_PASSWORD",""):
            for i in range(6):
                r=self.c.post("/api/contact",json=dict(nombre="Demo",email="test@example.com",mensaje="Test"))
                self.assertEqual(r.status_code, 200 if i<5 else 429)
            for i in range(9):
                r=self.c.get("/crm",auth=("admin","incorrecta"))
                self.assertEqual(r.status_code,401 if i<8 else 429)
            self.assertEqual(self.c.get("/crm",auth=self.auth).status_code,200)

