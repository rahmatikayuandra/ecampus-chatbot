
from flask import current_app
from google import genai


def generate_gemini_response(prompt):
    """
    Mengirim prompt ke Gemini dan mengembalikan teks respons.
    API key tidak ditulis langsung di dalam kode.
    """

    api_key = current_app.config.get("GEMINI_API_KEY")
    model = current_app.config.get("GEMINI_MODEL")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY belum dikonfigurasi."
        )

    client = genai.Client(api_key=api_key)

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt
        )

        if not response.text:
            raise RuntimeError(
                "Gemini tidak memberikan respons teks."
            )

        return response.text

    finally:
        client.close()
