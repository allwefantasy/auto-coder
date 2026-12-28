import importlib.util
import os
import pathlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


def _load_search_module():
    stubs = {
        "httpx": types.ModuleType("httpx"),
        "loguru": types.ModuleType("loguru"),
        "pydantic": types.ModuleType("pydantic"),
        "byzerllm": types.ModuleType("byzerllm"),
        "byzerllm.utils": types.ModuleType("byzerllm.utils"),
        "autocoder": types.ModuleType("autocoder"),
        "autocoder.utils": types.ModuleType("autocoder.utils"),
        "autocoder.utils.rest": types.ModuleType("autocoder.utils.rest"),
    }
    stubs["loguru"].logger = MagicMock()
    stubs["pydantic"].BaseModel = object
    stubs["pydantic"].Field = lambda *a, **kw: None
    stubs["byzerllm"].ByzerLLM = object
    stubs["byzerllm"].prompt = lambda *a, **kw: (lambda fn: fn)
    stubs["byzerllm.utils"].format_str_jinja2 = MagicMock()
    stubs["autocoder.utils.rest"].HttpDoc = object

    src_path = pathlib.Path(__file__).resolve().parent.parent / "src" / "autocoder" / "common" / "search.py"
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("autocoder_search_under_test", src_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


class TestGoogleCseConfigurableEndpoint(unittest.TestCase):
    def test_default_and_env_override(self):
        mod = _load_search_module()
        mock_resp = MagicMock(ok=True, status_code=200)
        mock_resp.json.return_value = {"items": [{"title": "T", "link": "https://example.org", "snippet": "S"}]}

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GOOGLE_CSE_URL", None)
            with patch.object(mod.requests, "get", return_value=mock_resp) as mget:
                res = mod.search_with_google("test query", "key1", "cx1")
        self.assertEqual(len(res), 1)
        mget.assert_called_once_with(
            "https://customsearch.googleapis.com/customsearch/v1",
            params={"key": "key1", "cx": "cx1", "q": "test query", "num": mod.REFERENCE_COUNT},
            timeout=mod.DEFAULT_SEARCH_ENGINE_TIMEOUT,
        )

        with patch.dict(os.environ, {"GOOGLE_CSE_URL": "https://custom.example.net/customsearch/v1"}):
            with patch.object(mod.requests, "get", return_value=mock_resp) as mget2:
                mod.search_with_google("test query", "key1", "cx1")
        mget2.assert_called_once_with(
            "https://custom.example.net/customsearch/v1",
            params={"key": "key1", "cx": "cx1", "q": "test query", "num": mod.REFERENCE_COUNT},
            timeout=mod.DEFAULT_SEARCH_ENGINE_TIMEOUT,
        )

        with patch.object(mod.requests, "get", return_value=mock_resp) as mget3:
            mod.search_with_google("test query", "key1", "cx1", endpoint="https://explicit.example.net/v1")
        mget3.assert_called_once_with(
            "https://explicit.example.net/v1",
            params={"key": "key1", "cx": "cx1", "q": "test query", "num": mod.REFERENCE_COUNT},
            timeout=mod.DEFAULT_SEARCH_ENGINE_TIMEOUT,
        )


if __name__ == "__main__":
    unittest.main()
