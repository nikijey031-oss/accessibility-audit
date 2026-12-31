"""Optional live configuration check. Run explicitly with python test_setup.py."""
from config import GeminiError, generate


if __name__ == "__main__":
    try:
        generate("Reply with OK.")
    except GeminiError as error:
        raise SystemExit(str(error)) from None
    print("Gemini returned a response.")
