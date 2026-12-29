import os
import tempfile
import unittest
from unittest.mock import patch

from call_function import execute_tool
from functions.get_file_content import get_file_content
from functions.get_files_info import get_files_info
from functions.run_python import run_python_file
from functions.write_file import write_file
from main import run_agent


class TestSandboxAndAgent(unittest.TestCase):
    def test_traversal_and_prefix_bypass_blocked(self):
        with tempfile.TemporaryDirectory() as parent:
            sandbox = os.path.join(parent, "app")
            sibling = os.path.join(parent, "app_secret")
            os.makedirs(sandbox)
            os.makedirs(sibling)
            with open(os.path.join(sibling, "secret.txt"), "w", encoding="utf-8") as f:
                f.write("TOP_SECRET")

            res_parent = get_files_info(sandbox, "..")
            self.assertIn("escapes", res_parent)

            res_prefix = get_file_content(sandbox, "../app_secret/secret.txt")
            self.assertIn("escapes", res_prefix)

            res_write = write_file(sandbox, "../app_secret/pwn.txt", "bad")
            self.assertIn("escapes", res_write)

    def test_run_python_without_args_and_nonzero_preserves_stderr(self):
        out = run_python_file("Calculator", "tests.py")
        self.assertIn("EXIT_CODE: 0", out)
        self.assertIn("OK", out)

        with tempfile.TemporaryDirectory() as tmp:
            write_file(tmp, "fail.py", "import sys\nprint('before fail')\nraise RuntimeError('boom')\n")
            res = run_python_file(tmp, "fail.py")
            self.assertIn("EXIT_CODE: 1", res)
            self.assertIn("before fail", res)
            self.assertIn("RuntimeError: boom", res)

    def test_unknown_tool_and_bad_args_return_error_dict(self):
        res_unknown = execute_tool("nonexistent", {}, "Calculator")
        self.assertIn("error", res_unknown)

        res_bad = execute_tool("write_file", {"unexpected_arg": 123}, "Calculator")
        self.assertIn("error", res_bad)

    def test_multi_provider_tool_failover_groq_to_openrouter(self):
        with patch.dict(
            os.environ,
            {"GROQ_API_KEY": "g_key", "OPENROUTER_API_KEY": "or_key", "GEMINI_API_KEY": ""},
            clear=False,
        ):
            def fake_post(url, headers=None, json=None, timeout=35):
                class Resp:
                    def __init__(self, code, data, text=""):
                        self.status_code = code
                        self._data = data
                        self.text = text
                    def json(self):
                        return self._data

                if "groq.com" in url:
                    return Resp(429, {}, "rate limited")
                return Resp(
                    200,
                    {
                        "choices": [{"message": {"role": "assistant", "content": "Verified tests pass."}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                    },
                )

            with patch("main.requests.post", side_effect=fake_post):
                answer = run_agent("Check tests", target_directory="Calculator")
            self.assertEqual(answer, "Verified tests pass.")


if __name__ == "__main__":
    unittest.main()
