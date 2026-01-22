import os
import requests
import json
import base64
from docx.shared import Inches
import re
import subprocess
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def get_gemini_response(image_path, api_key):
    """
    Sends image to Gemini API and requests text transcription + Python code for diagrams.
    """
    try:
        with open(image_path, "rb") as f:
            image_data = f.read()

        base64_image = base64.b64encode(image_data).decode('utf-8')

        # Keep original behavior: dynamic model discovery
        model_name = "gemini-1.0-pro-vision"  # safe default

        try:
            models_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
            m_resp = requests.get(models_url).json()
            for m in m_resp.get('models', []):
                if 'generateContent' in m.get('supportedGenerationMethods', []):
                    model_name = m['name'].replace("models/", "")
                    break
        except Exception:
            pass

        logging.info(f"Using model: {model_name}")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        headers = {'Content-Type': 'application/json'}

        prompt_text = """
You are an expert OCR and technical diagram transcription system.

TASK:
1. Transcribe all text from the image accurately.
2. If you see diagrams, charts, graphs, or technical illustrations:
   - DO NOT describe them in text.
   - Write a Python script using matplotlib to recreate the diagram.
   - Place code inside:
     [[DIAGRAM_CODE_START]] ... [[DIAGRAM_CODE_END]]
   - Save figure as 'generated_diagram.png'
"""

        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt_text},
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": base64_image
                        }
                    }
                ]
            }]
        }

        response = requests.post(url, headers=headers, data=json.dumps(payload))

        if response.status_code != 200:
            logging.error(response.text)
            return None

        result = response.json()
        return result['candidates'][0]['content']['parts'][0]['text']

    except Exception as e:
        logging.error(f"Gemini API error: {e}")
        return None


def execute_diagram_code(code, unique_id):
    """
    Executes generated matplotlib code and saves diagram image.
    """
    base_dir = os.getcwd()
    code_dir = os.path.join(base_dir, "diagram_code")
    os.makedirs(code_dir, exist_ok=True)

    script_path = os.path.join(code_dir, f"diag_{unique_id}.py")
    image_path = os.path.join(code_dir, f"diag_{unique_id}.png")

    code = code.replace("generated_diagram.png", image_path.replace("\\", "/"))

    with open(script_path, "w", encoding="utf-8") as f:
        f.write(code)

    try:
        subprocess.run(["python", script_path], timeout=30, check=True)
        if os.path.exists(image_path):
            return image_path
        return None
    except Exception as e:
        logging.error(f"Diagram execution failed: {e}")
        return None


def process(image_path, doc, api_key):
    """
    Full pipeline for one image.
    """
    response_text = get_gemini_response(image_path, api_key)
    if not response_text:
        return False

    parts = re.split(
        r'\[\[DIAGRAM_CODE_START\]\](.*?)\[\[DIAGRAM_CODE_END\]\]',
        response_text,
        flags=re.DOTALL
    )

    for i, part in enumerate(parts):
        if i % 2 == 0:
            if part.strip():
                doc.add_paragraph(part.strip())
        else:
            code_block = part.replace("```python", "").replace("```", "").strip()
            img_path = execute_diagram_code(code_block, f"{i}")
            if img_path:
                doc.add_picture(img_path, width=Inches(5))
            else:
                doc.add_paragraph("[Diagram generation failed]")

    return True
