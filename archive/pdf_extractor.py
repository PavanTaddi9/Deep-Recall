import os
from PyPDF2 import PdfReader
import fitz
from ocr import image_to_text
import base64
import json
import base64
from PIL import Image
from io import BytesIO
def extract_text_from_pdf(file_path):
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    return text


def extract_images(pdf_path: str, api_key=None):
    texts = [] 
    doc = fitz.open(pdf_path)

    for page_num in range(0,min(5,doc.page_count)):
        page = doc[page_num]

        pix = page.get_pixmap(dpi=300)
        img = Image.open(BytesIO(pix.tobytes("png")))

        buffer = BytesIO()
        img.save(buffer, format="JPEG")
        jpeg_bytes = buffer.getvalue()

        base64_image = base64.b64encode(jpeg_bytes).decode('utf-8')

        try:
            ocr_response = image_to_text(base64_image, api_key=api_key)
            if ocr_response and hasattr(ocr_response, 'pages') and ocr_response.pages:
                print(f"processed{page_num}")
                page_texts = [page_obj.markdown for page_obj in ocr_response.pages if hasattr(page_obj, 'markdown')]
                combined_text = "".join(page_texts)
                texts.append(combined_text)
            else:
                print(f"Page {page_num + 1}: No valid OCR content found.")
                texts.append("")
        except Exception as e:
            print(f"Failed to process page {page_num + 1}: {str(e)}")
            texts.append("")
    
    return texts

def extract_paragraphs_from_text(text):
    return [para.strip() for para in text.split("\n\n") if para.strip()]


def process_single_pdf(file_path: str, api_key=None):
    """Process a single PDF and return combined extracted text (all pages).

    Returns a single string containing the concatenated page OCR/text.
    """
    try:
        texts = extract_images(file_path, api_key=api_key)
        combined_pdf_text = "\n".join(texts)
        return combined_pdf_text
    except Exception as e:
        print(f"Error processing single pdf {file_path}: {e}")
        return ""

def process_pdfs_in_directory(directory_path, output_file="combined_output.txt"):
    pdf_files = [file for file in os.listdir(directory_path) if file.endswith('.pdf')]
    all_texts = []

    for pdf_file in pdf_files:
        file_path = os.path.join(directory_path, pdf_file)
        print(f"Processing: {file_path}")
        try:
            texts = extract_images(file_path)  # list of page texts
            combined_pdf_text = "\n".join(texts)  # combine pages
            all_texts.append(f"--- {pdf_file} ---\n{combined_pdf_text}\n")
        except Exception as e:
            print(f"Error processing {pdf_file}: {e}")

    # Write everything into one file
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(all_texts))

    print(f"✅ All extracted text saved to {output_file}")

    # Return the list of per-file extracted text blocks for programmatic use
    return all_texts
