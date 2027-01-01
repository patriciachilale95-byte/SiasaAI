import json
from unittest.mock import patch
from urllib.error import HTTPError

from django.test import SimpleTestCase, TestCase, override_settings

from .groq_client import GroqClientError, generate_answer
from .question_guardrails import (
    OUT_OF_SCOPE_MESSAGE,
    match_tanzanian_political_question,
)
from .views import render_answer_markdown


class QuestionGuardrailTests(SimpleTestCase):
    def test_accepts_broad_tanzanian_political_topics(self):
        examples = (
            "What does Tanzania's National Assembly do?",
            "How are a president and prime minister different?",
            "When did Tanzania become independent?",
            "How do Tanzanian elections work?",
            "What does the constitution say about local government?",
            "Who leads CCM?",
            "What does siasa mean in Tanzania?",
            "How does democracy work in Tanzania?",
            "What powers does Zanzibar's House of Representatives have?",
        )

        for question in examples:
            with self.subTest(question=question):
                self.assertEqual(
                    match_tanzanian_political_question(question),
                    question,
                )

    def test_rejects_nonpolitical_and_mixed_scope_questions(self):
        for question in (
            "Where should I go sightseeing in Zanzibar?",
            "How do I bake a cake?",
            "What are Tanzania's most popular beaches?",
            "How do Tanzanian elections work? Also explain cryptocurrency.",
            "Who is the prime minister? Tell me a joke.",
        ):
            with self.subTest(question=question):
                self.assertIsNone(match_tanzanian_political_question(question))

    def test_rejects_empty_or_oversized_questions(self):
        self.assertIsNone(match_tanzanian_political_question(" "))
        self.assertIsNone(
            match_tanzanian_political_question("election " * 300)
        )


class GroqClientTests(TestCase):
    @override_settings(GROQ_API_KEY="test-key", GROQ_MODEL="test-model")
    @patch("qa_system.groq_client.urlopen")
    def test_sends_question_to_configured_groq_model(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "## Answer\n\nYes."}}]}
        ).encode("utf-8")

        answer = generate_answer("Is this a question?")

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(answer, "## Answer\n\nYes.")
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["messages"][-1]["content"], "Is this a question?")
        self.assertIn(
            "focused exclusively on Tanzanian politics",
            payload["messages"][0]["content"],
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request.get_header("User-agent"), "SiasaAI/1.0")

    @override_settings(GROQ_API_KEY="")
    def test_requires_an_api_key(self):
        with self.assertRaisesMessage(GroqClientError, "Set GROQ_API_KEY"):
            generate_answer("What is democracy?")

    @override_settings(GROQ_API_KEY="test-key", GROQ_MODEL="missing-model")
    @patch("qa_system.groq_client.urlopen")
    def test_explains_model_access_errors(self, urlopen):
        urlopen.side_effect = HTTPError(
            "https://api.groq.com/openai/v1/chat/completions",
            404,
            "Not found",
            {},
            None,
        )

        with self.assertRaisesMessage(GroqClientError, "GROQ_MODEL"):
            generate_answer("What is democracy?")


class AnswerRenderingTests(TestCase):
    @override_settings(
        DEBUG=False,
        ALLOWED_HOSTS=["testserver"],
        SECURE_SSL_REDIRECT=True,
    )
    def test_healthcheck_returns_success(self):
        response = self.client.get("/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ok")

    def test_homepage_does_not_render_reference_photo_controls(self):
        response = self.client.get("/")

        self.assertNotContains(response, 'id="imageForm"')
        self.assertNotContains(response, 'id="leader_image"')
        self.assertNotContains(response, "Upload a reference photograph")

    def test_renders_markdown_and_removes_unsafe_html(self):
        rendered = render_answer_markdown(
            "## Result\n\n**Important**\n\n"
            "<script>alert('unsafe')</script>\n\n"
            "[bad link](javascript:alert(1))"
        )

        self.assertIn("<h2>Result</h2>", rendered)
        self.assertIn("<strong>Important</strong>", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("javascript:", rendered)

    @patch("qa_system.views.generate_answer")
    def test_tanzanian_political_question_displays_markdown_answer(
        self, generate_answer_mock
    ):
        generate_answer_mock.return_value = "## Direct answer\n\n**Yes.**"
        response = self.client.post(
            "/",
            {
                "action": "ask_text",
                "question": "How do Tanzanian elections work?",
            },
            follow=True,
        )

        self.assertRedirects(response, "/")
        self.assertContains(response, "<h2>Direct answer</h2>", html=True)
        self.assertContains(response, "<strong>Yes.</strong>", html=True)
        generate_answer_mock.assert_called_once_with("How do Tanzanian elections work?")

    @patch("qa_system.views.generate_answer")
    def test_out_of_scope_question_is_rejected_without_calling_groq(
        self, generate_answer_mock
    ):
        response = self.client.post(
            "/",
            {"action": "ask_text", "question": "How do I bake a cake?"},
            follow=True,
        )

        self.assertContains(
            response,
            "I can help with Tanzanian politics,",
        )
        generate_answer_mock.assert_not_called()

    @patch("qa_system.views.generate_answer")
    def test_mixed_political_and_unrelated_question_is_rejected(
        self, generate_answer_mock
    ):
        response = self.client.post(
            "/",
            {
                "action": "ask_text",
                "question": (
                    "How do Tanzanian elections work? Also explain cryptocurrency."
                ),
            },
            follow=True,
        )

        self.assertContains(
            response,
            "I can help with Tanzanian politics,",
        )
        generate_answer_mock.assert_not_called()
