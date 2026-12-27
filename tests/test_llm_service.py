"""Testy uslugi LLM. Wiekszosc uzywa atrapy klienta, wiec nie potrzeba Ollamy."""

import socket
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
from ollama import ResponseError

from notebook.llm_service import (
    EmptyResponseError,
    InvalidResponseError,
    LlmError,
    LlmTimeoutError,
    LocalNoteAssistant,
    ModelNotFoundError,
    ServerUnavailableError,
    parse_tags,
)


def fake_response(text):
    """Udaje odpowiedz klienta Ollama: response.message.content."""
    return SimpleNamespace(message=SimpleNamespace(content=text))


def make_assistant(chat_result=None, chat_error=None, model="test-model"):
    client = Mock()
    if chat_error is not None:
        client.chat.side_effect = chat_error
    else:
        client.chat.return_value = chat_result
    return LocalNoteAssistant(model=model, timeout_seconds=5, client=client), client


class SummarizeTest(unittest.TestCase):
    def test_returns_trimmed_summary(self):
        assistant, _ = make_assistant(fake_response("  - punkt 1\n- punkt 2  \n"))
        self.assertEqual(assistant.summarize("Dluga notatka"), "- punkt 1\n- punkt 2")

    def test_request_contains_model_note_and_instructions(self):
        assistant, client = make_assistant(fake_response("- ok"), model="moj-model")
        assistant.summarize("Zażółć gęślą jaźń")

        kwargs = client.chat.call_args.kwargs
        self.assertEqual(kwargs["model"], "moj-model")
        roles = [message["role"] for message in kwargs["messages"]]
        self.assertEqual(roles, ["system", "user"])
        self.assertIn("Zażółć gęślą jaźń", kwargs["messages"][1]["content"])
        self.assertIn("nie dopisuj faktów", kwargs["messages"][0]["content"])

    def test_empty_note_does_not_call_model(self):
        assistant, client = make_assistant(fake_response("x"))
        with self.assertRaises(ValueError):
            assistant.summarize("   ")
        client.chat.assert_not_called()

    def test_empty_response(self):
        for empty in ("", "   \n", None):
            assistant, _ = make_assistant(fake_response(empty))
            with self.assertRaises(EmptyResponseError):
                assistant.summarize("tresc")

    def test_response_without_message(self):
        assistant, _ = make_assistant(SimpleNamespace())
        with self.assertRaises(EmptyResponseError):
            assistant.summarize("tresc")


class ErrorHandlingTest(unittest.TestCase):
    def test_server_unavailable(self):
        assistant, _ = make_assistant(chat_error=ConnectionError("brak polaczenia"))
        with self.assertRaises(ServerUnavailableError) as context:
            assistant.summarize("tresc")
        self.assertIn("Ollama", str(context.exception))

    def test_timeout(self):
        assistant, _ = make_assistant(chat_error=httpx.ReadTimeout("za wolno"))
        with self.assertRaises(LlmTimeoutError) as context:
            assistant.summarize("tresc")
        self.assertIn("timeout_seconds", str(context.exception))

    def test_missing_model_message_has_name_and_hint(self):
        error = ResponseError("model not found", 404)
        assistant, _ = make_assistant(chat_error=error, model="nie-ma-takiego")
        with self.assertRaises(ModelNotFoundError) as context:
            assistant.summarize("tresc")
        message = str(context.exception)
        self.assertIn("nie-ma-takiego", message)
        self.assertIn("ollama pull", message)
        self.assertIn("config.json", message)

    def test_other_response_error(self):
        assistant, _ = make_assistant(chat_error=ResponseError("blad serwera", 500))
        with self.assertRaises(LlmError):
            assistant.summarize("tresc")

    def test_all_errors_share_base_class(self):
        for error_class in (
            ServerUnavailableError,
            ModelNotFoundError,
            LlmTimeoutError,
            EmptyResponseError,
            InvalidResponseError,
        ):
            self.assertTrue(issubclass(error_class, LlmError))


class TagsTest(unittest.TestCase):
    def test_generate_tags(self):
        assistant, _ = make_assistant(fake_response("Python, SQLite, notatki"))
        self.assertEqual(assistant.generate_tags("tresc"), ["python", "sqlite", "notatki"])

    def test_parse_tags_cleans_formatting(self):
        self.assertEqual(parse_tags("1. Python\n2) sqlite\n- #gui"), ["python", "sqlite", "gui"])

    def test_parse_tags_removes_duplicates_and_empty_items(self):
        self.assertEqual(parse_tags("a, A, , b;"), ["a", "b"])

    def test_parse_tags_keeps_polish_characters(self):
        self.assertEqual(parse_tags("zażółć, gęślą jaźń"), ["zażółć", "gęślą jaźń"])

    def test_parse_tags_limits_count(self):
        self.assertEqual(len(parse_tags(", ".join(f"t{i}" for i in range(20)))), 8)

    def test_sentence_instead_of_tags_is_invalid(self):
        with self.assertRaises(InvalidResponseError):
            parse_tags("Oto tagi: python, sqlite")
        with self.assertRaises(InvalidResponseError):
            parse_tags("To jest bardzo długie zdanie które nie jest tagiem")

    def test_no_tags_is_invalid(self):
        for raw in ("", " , ; ", "\n"):
            with self.assertRaises(InvalidResponseError):
                parse_tags(raw)

    def test_assistant_rejects_invalid_model_answer(self):
        assistant, _ = make_assistant(fake_response("Niestety nie mogę pomóc w tej sprawie."))
        with self.assertRaises(InvalidResponseError):
            assistant.generate_tags("tresc")


# ----------------------------------------------------------------------
# testy z prawdziwym klientem Ollama (ale bez prawdziwej Ollamy)
# ----------------------------------------------------------------------


class SlowHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        time.sleep(1.5)  # udaje bardzo dlugo odpowiadajacy model
        try:
            self.send_response(200)
            self.end_headers()
        except OSError:
            pass  # klient zdazyl sie rozlaczyc po timeoucie

    def log_message(self, *args):
        pass


class RealClientTest(unittest.TestCase):
    def test_short_timeout_gives_controlled_error(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            host = f"http://127.0.0.1:{server.server_address[1]}"
            assistant = LocalNoteAssistant("model", host=host, timeout_seconds=0.3)

            started = time.time()
            with self.assertRaises(LlmTimeoutError):
                assistant.summarize("tresc")
            self.assertLess(time.time() - started, 1.2)
        finally:
            server.shutdown()
            server.server_close()

    def test_server_not_running_gives_controlled_error(self):
        # wolny port, na ktorym nikt nie nasluchuje
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        # Windows odrzuca polaczenie z zamknietym portem dopiero po ok. 2 s,
        # dlatego timeout jest wiekszy.
        assistant = LocalNoteAssistant("model", host=f"http://127.0.0.1:{port}", timeout_seconds=10)
        with self.assertRaises(ServerUnavailableError):
            assistant.summarize("tresc")


if __name__ == "__main__":
    unittest.main()
