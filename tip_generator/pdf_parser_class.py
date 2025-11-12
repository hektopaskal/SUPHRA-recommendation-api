import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
from loguru import logger

class PDFParser:
    def __init__(self, text):
        self.text = text

    @classmethod
    def from_pdf(cls, pdf_stream : bytes, lang : str = "eng"):
        # Load PDF from bytes
        pdf_document = fitz.open(stream=pdf_stream, filetype="pdf")
        full_text = ""

        for page_num in range(len(pdf_document)):
            page = pdf_document.load_page(page_num)
            text = page.get_text()

            if text.strip():
                full_text += text + "\n"
            else:
                # If no text found, try OCR
                pix = page.get_pixmap()
                img_data = pix.tobytes("png")
                image = Image.open(io.BytesIO(img_data))
                ocr_text = pytesseract.image_to_string(image, lang=lang)
                full_text += ocr_text + "\n"

        return cls(full_text.strip())