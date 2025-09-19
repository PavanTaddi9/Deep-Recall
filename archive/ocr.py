import base64
import os
from mistralai import Mistral

def image_to_text(base64_image: str, api_key=None):
    if api_key is None:
        try:
            api_key = os.environ["MISTRAL_API_KEY"]
        except KeyError:
            print("Error: MISTRAL_API_KEY environment variable not found.")
            return None

    try:
        client = Mistral(api_key=api_key)
        
        ocr_response = client.ocr.process(
            model="mistral-ocr-latest",
            document={
                "type": "image_url",
                "image_url": f"data:image/jpeg;base64,{base64_image}"
            },
            include_image_base64=True
        )
        print(ocr_response)
        return ocr_response
        
    except Exception as e:
        print(f"Error processing OCR: {e}")
        return None
