import unittest
from app.services.classifier import classify

class ClassifierTests(unittest.TestCase):
    def test_vpn(self):
        self.assertEqual(classify('VPN keeps disconnecting')['category'], 'Network>VPN')
    def test_spill(self):
        self.assertEqual(classify('Coffee spilled on laptop')['category'], 'Hardware>Damage')
    def test_printer(self):
        self.assertEqual(classify('Printer cannot print')['category'], 'Printing')

if __name__ == '__main__':
    unittest.main()
