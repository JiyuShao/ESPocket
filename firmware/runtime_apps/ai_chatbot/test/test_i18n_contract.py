"""Keep Runtime App translations complete and placeholder-compatible."""
import json
import re
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1]


def strings(locale):
    value = json.loads((APP / "src/res/i18n" / f"{locale}.json").read_text())
    return value["data"]["aiChatbot"]["i18n"]["strings"]


class I18nContractTest(unittest.TestCase):
    def test_locales_have_same_keys_and_placeholders(self):
        english = strings("en")
        chinese = strings("zh_CN")
        self.assertEqual(set(english), set(chinese))
        for key in english:
            self.assertTrue(english[key], f"empty English translation: {key}")
            self.assertTrue(chinese[key], f"empty Chinese translation: {key}")
            self.assertEqual(
                sorted(re.findall(r"\{\d+\}", english[key])),
                sorted(re.findall(r"\{\d+\}", chinese[key])),
                key,
            )

    def test_lifecycle_translation_keys_are_declared(self):
        source = (APP / "src/app/chatbot/lifecycle.js").read_text()
        declared = set(strings("en"))
        used = set(re.findall(r'\btr\("([^"$]+)"', source))
        self.assertFalse(used - declared, f"lifecycle keys missing from i18n: {sorted(used - declared)}")


if __name__ == "__main__":
    unittest.main()
