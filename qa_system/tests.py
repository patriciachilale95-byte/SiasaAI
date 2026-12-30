import json
from unittest.mock import patch
from urllib.error import HTTPError

from django.test import SimpleTestCase, TestCase, override_settings

from .groq_client import GroqClientError, generate_answer
from .question_guardrails import ALLOWED_QUESTIONS, OUT_OF_SCOPE_MESSAGE, match_allowed_question
from .views import render_answer_markdown


class QuestionGuardrailTests(SimpleTestCase):
    def test_accepts_the_five_allowed_topics_and_common_paraphrases(self):
        examples = (
            (
                "What does the National Assembly do?",
                ALLOWED_QUESTIONS["assembly_role"],
            ),
            (
                "How are a president and prime minister different?",
                ALLOWED_QUESTIONS["president_prime_minister_difference"],
            ),
            (
                "When did Tanzania become independent?",
                ALLOWED_QUESTIONS["tanzania_independence_year"],
            ),
            (
                "Who was Tanzania's first president?",
                ALLOWED_QUESTIONS["first_tanzanian_president"],
            ),
            (
                "Who is Tanzania's current prime minister?",
                ALLOWED_QUESTIONS["tanzanian_prime_minister"],
            ),
        )

        for question, expected in examples:
            with self.subTest(question=question):
                self.assertEqual(match_allowed_question(question), expected)

    def test_rejects_questions_outside_the_five_topics(self):
        for question in (
            "What is democracy?",
            "Who is the president of Tanzania?",
            "What are the prime minister's responsibilities?",
            "Tell me about Tanzania's history.",
        ):
            with self.subTest(question=question):
                self.assertIsNone(match_allowed_question(question))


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
    def test_text_question_displays_markdown_answer(self, generate_answer_mock):
        generate_answer_mock.return_value = "## Direct answer\n\n**Yes.**"
        response = self.client.post(
            "/",
            {
                "action": "ask_text",
                "question": (
                    "When did Tanzania become independent? Also explain cryptocurrency."
                ),
            },
            follow=True,
        )

        self.assertRedirects(response, "/")
        self.assertContains(response, "<h2>Direct answer</h2>", html=True)
        self.assertContains(response, "<strong>Yes.</strong>", html=True)
        self.assertNotIn("cryptocurrency", generate_answer_mock.call_args.args[0])
        generate_answer_mock.assert_called_once_with(
            ALLOWED_QUESTIONS["tanzania_independence_year"]
        )

    @patch("qa_system.views.generate_answer")
    def test_out_of_scope_question_is_rejected_without_calling_groq(
        self, generate_answer_mock
    ):
        response = self.client.post(
            "/",
            {"action": "ask_text", "question": "What is democracy?"},
            follow=True,
        )

        self.assertContains(
            response,
            "I can only answer questions about these five topics:",
        )
        generate_answer_mock.assert_not_called()
