import unittest
from unittest.mock import patch
from app.services.classifier import classify

class ClassifierTests(unittest.TestCase):
    def test_vpn(self):
        self.assertEqual(classify('VPN keeps disconnecting')['category'], 'Network>VPN')
    def test_spill(self):
        self.assertEqual(classify('Coffee spilled on laptop')['category'], 'Hardware>Damage')
    def test_printer(self):
        self.assertEqual(classify('Printer cannot print')['category'], 'Printing')

    @patch('app.services.classifier.get_llm_client')
    def test_policy_refusal_path_does_not_call_llm(self, get_client):
        result = classify('Reset another employee password', use_llm=False)
        self.assertEqual(result['source'], 'keyword_fallback_policy_only')
        get_client.assert_not_called()

if __name__ == '__main__':
    unittest.main()
