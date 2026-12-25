import io
import unittest
from reportlab.pdfgen import canvas
from fastapi.testclient import TestClient
from app.main import app

def sample_pdf():
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer)
    for line in ['Document security and encrypted storage', 'The records use encryption to protect sensitive information', 'Security policies require a password for access']:
        c.drawString(50, 700 - ['Document security and encrypted storage', 'The records use encryption to protect sensitive information', 'Security policies require a password for access'].index(line)*20, line)
    c.showPage()
    c.drawString(50,700,'Order processing and payment reconciliation')
    c.drawString(50,680,'Payments received are reconciled against purchase orders each week')
    c.showPage()
    c.drawString(50,700,'Employee leave and holiday policy')
    c.drawString(50,680,'Annual holiday requests must be approved by the team manager')
    c.save()
    return buffer.getvalue()

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def upload(self):
        response = self.client.post('/api/document', files={'file': ('sample.pdf',sample_pdf(),'application/pdf')})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_home_and_health(self):
        self.assertIn('PaperLens',self.client.get('/').text)
        self.assertEqual(self.client.get('/health').json()['status'],'ok')

    def test_upload_cite_and_delete(self):
        doc = self.upload()
        self.assertIn('Latent semantic analysis',doc['backend'])
        self.assertEqual(doc['passages'],3)
        result = self.client.post('/api/ask', json={'document_id':doc['document_id'],'question':'What are payments reconciled against?','top_k':3})
        self.assertEqual(result.status_code,200,result.text)
        data = result.json()
        self.assertEqual(data['answer_page'],2)
        self.assertIn('purchase orders',data['answer'])
        self.assertEqual(data['sources'][0]['page'],2)
        self.assertEqual(self.client.delete('/api/document/'+doc['document_id']).status_code,200)
        self.assertEqual(self.client.post('/api/ask', json={'document_id':doc['document_id'],'question':'payments'}).status_code,404)

    def test_no_match(self):
        doc=self.upload()
        data=self.client.post('/api/ask',json={'document_id':doc['document_id'],'question':'zebra xylophone'}).json()
        self.assertEqual(data['sources'],[])
        self.assertIsNone(data['answer'])

    def test_non_pdf(self):
        r=self.client.post('/api/document',files={'file':('bad.txt',b'hello','text/plain')})
        self.assertEqual(r.status_code,400)

if __name__=='__main__':
    unittest.main()
