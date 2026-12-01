import os
import unittest
from unittest.mock import patch

from app.services.llm_client import get_llm_client, OpenAICompatibleClient


class GroqClientTests(unittest.TestCase):
    def test_groq_provider_uses_groq_endpoint_and_key(self):
        with patch.dict(os.environ, {'LLM_PROVIDER': 'groq', 'GROQ_API_KEY': 'test-secret-key'}, clear=False):
            os.environ.pop('LLM_BASE_URL', None)
            os.environ.pop('LLM_MODEL', None)
            client = get_llm_client()
        self.assertIsInstance(client, OpenAICompatibleClient)
        self.assertEqual(client.base_url, 'https://api.groq.com/openai/v1')
        self.assertEqual(client.api_key, 'test-secret-key')
        self.assertEqual(client.model, 'openai/gpt-oss-20b')

    def test_groq_requires_api_key(self):
        with patch.dict(os.environ, {'LLM_PROVIDER': 'groq'}, clear=False):
            os.environ.pop('GROQ_API_KEY', None)
            os.environ.pop('LLM_API_KEY', None)
            with self.assertRaises(RuntimeError):
                get_llm_client()

    @patch('app.services.llm_client.httpx.post')
    def test_chat_completion_posts_json_mode_to_groq(self, post):
        class Response:
            def raise_for_status(self):
                return None
            def json(self):
                return {'choices': [{'message': {'content': '{"answer":"Restart the VPN client.","citations":["KB01"]}'}}]}
        post.return_value = Response()
        client = OpenAICompatibleClient('https://api.groq.com/openai/v1', 'test-key', 'openai/gpt-oss-20b')
        result = client.draft_answer('VPN drops', [{'id': 'KB01', 'title': 'VPN', 'safe_content': 'Restart the VPN client.'}])
        self.assertEqual(result['citations'], ['KB01'])
        args, kwargs = post.call_args
        self.assertEqual(args[0], 'https://api.groq.com/openai/v1/chat/completions')
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer test-key')
        self.assertEqual(kwargs['json']['response_format'], {'type': 'json_object'})


if __name__ == '__main__':
    unittest.main()
