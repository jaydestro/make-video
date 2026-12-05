import ast
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ROOT / ".github" / "skills" / "make-video" / "references"
HELPERS = (
    ROOT / "scripts" / "prereqs.py",
    ROOT / ".github" / "skills" / "make-video" / "scripts" / "foundry.py",
    ROOT / "examples" / "voices" / "synthesize.py",
)


def sections(filename, heading):
    text = (REFERENCES / filename).read_text(encoding="utf-8")
    normal, operator = text.split(heading, 1)
    return normal, operator


class ReadinessSecurity(unittest.TestCase):
    def test_normal_routes_do_not_contain_privileged_commands(self):
        forbidden = re.compile(
            r"\b(?:sudo|doas|pkexec|runas|winget\s+install|brew\s+install|"
            r"apt(?:-get)?\s+install|pip\s+install|"
            r"az\s+(?:role\s+assignment\s+create|resource\s+create|"
            r"cognitiveservices\s+account\s+create))\b",
            re.IGNORECASE,
        )
        for filename, heading in (
            ("readiness.md", "## Operator-only setup handoff"),
            ("voice.md", "### Operator-only Foundry setup handoff"),
        ):
            with self.subTest(filename=filename):
                normal, _ = sections(filename, heading)
                self.assertIsNone(forbidden.search(normal))

    def test_operator_handoffs_separate_setup_and_return(self):
        readiness, local = sections("readiness.md", "## Operator-only setup handoff")
        voice, azure = sections("voice.md", "### Operator-only Foundry setup handoff")
        self.assertIn("Discovery is read-only", readiness)
        self.assertIn("video agent does not execute system installs", local)
        self.assertIn("private 64-bit Python 3.13 virtual environment", local)
        self.assertIn("return to the original video checkpoint", local)
        self.assertIn("video agent does not execute resource creation", azure)
        self.assertIn("explicit approval", azure)
        self.assertIn("Cognitive Services OpenAI User", azure)
        self.assertIn("scoped to that account", azure)
        self.assertIn("properties.disableLocalAuth: true", azure)
        self.assertIn("return to the original video checkpoint", azure)
        self.assertNotIn("Cognitive Services OpenAI User", voice)

    def test_normal_routes_keep_authentication_and_credentials_opaque(self):
        readiness, operator = sections("readiness.md", "## Operator-only setup handoff")
        voice, _ = sections("voice.md", "### Operator-only Foundry setup handoff")
        forbidden = re.compile(
            r"\baz\s+(?:login|account\s+get-access-token)\b|"
            r"\bbearer\b|\b(?:authorization|api-key)\s+header\b|"
            r"\bPOST\s+to\b",
            re.IGNORECASE,
        )
        for normal in (readiness, voice):
            self.assertIsNone(forbidden.search(normal))
        self.assertIn("`az login`", operator)
        self.assertIn("handles Entra credentials internally", voice)
        self.assertIn("does not expose a token", voice)
        self.assertIn("documented authorized connector", voice)

    def test_runtime_helpers_have_no_privileged_command_literals(self):
        forbidden = re.compile(
            r"(?:^|\s)(?:sudo|doas|pkexec|runas|apt(?:-get)?|winget|brew|"
            r"pip|az\s+(?:role|resource|deployment|cognitiveservices))"
            r"(?:\s|$)",
            re.IGNORECASE,
        )
        for path in HELPERS:
            with self.subTest(path=path.name):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertIsNone(forbidden.search(node.value), node.value)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        self.assertNotIn(
                            (ast.unparse(node.func.value), node.func.attr),
                            {("os", "system"), ("os", "popen"), ("subprocess", "Popen")},
                        )

    def test_foundry_azure_commands_are_read_only(self):
        path = HELPERS[1]
        tree = ast.parse(path.read_text(encoding="utf-8"))
        commands = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "run_az":
                command = node.args[0]
                self.assertIsInstance(command, ast.List)
                commands.append(tuple(
                    item.value for item in command.elts
                    if isinstance(item, ast.Constant) and isinstance(item.value, str)
                ))
        self.assertEqual(len(commands), 3)
        self.assertTrue(any(command[:3] == ("rest", "--method", "GET") for command in commands))
        self.assertTrue(any(command[:2] == ("account", "show") for command in commands))
        self.assertTrue(any(command[:2] == ("account", "get-access-token") for command in commands))


if __name__ == "__main__":
    unittest.main()
