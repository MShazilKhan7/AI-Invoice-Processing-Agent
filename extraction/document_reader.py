import io
import os
from dataclasses import dataclass

import fitz
import pytesseract
from PIL import Image, ImageOps

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


@dataclass
class DocumentResult:
    filename: str
    extracted_text: str
    extraction_method: str
    page_count: int


class DocumentProcessingError(Exception):
    pass


def extract_from_image(image):
    """Extract text from an image using OCR."""

    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")

    text = pytesseract.image_to_string(
        image,
        config="--psm 6"
    )

    return text.strip()


def process_pdf(file_bytes, filename):
    """Extract text from a PDF, using OCR when necessary."""

    try:
        document = fitz.open(
            stream=file_bytes,
            filetype="pdf"
        )

        if document.is_encrypted:
            raise DocumentProcessingError(
                "Password-protected PDFs are not supported."
            )

        if len(document) > 20:
            raise DocumentProcessingError(
                "PDF exceeds the 20-page processing limit."
            )

        extracted_pages = []
        methods = set()

        for page in document:

            # First attempt: native PDF text extraction
            text = page.get_text("text").strip()

            # Fallback: OCR if the page has little readable text
            if len(text) < 40:

                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2, 2),
                    alpha=False
                )

                image = Image.open(
                    io.BytesIO(pix.tobytes("png"))
                )

                text = extract_from_image(image)
                methods.add("OCR")

            else:
                methods.add("PDF text extraction")

            extracted_pages.append(
                f"--- Page {page.number + 1} ---\n{text}"
            )

        document.close()

        if not any(
            len(page.strip()) > 20
            for page in extracted_pages
        ):
            raise DocumentProcessingError(
                "No readable text found in the PDF."
            )

        return DocumentResult(
            filename=filename,
            extracted_text="\n\n".join(extracted_pages),
            extraction_method=" + ".join(sorted(methods)),
            page_count=len(extracted_pages)
        )

    except DocumentProcessingError:
        raise

    except Exception as error:
        raise DocumentProcessingError(
            f"Unable to process PDF: {error}"
        ) from error


def process_image(file_bytes, filename):
    """Extract text from an image."""

    try:
        image = Image.open(io.BytesIO(file_bytes))

        text = extract_from_image(image)

        if len(text) < 10:
            raise DocumentProcessingError(
                "No readable text found in the image."
            )

        return DocumentResult(
            filename=filename,
            extracted_text=text,
            extraction_method="OCR",
            page_count=1
        )

    except DocumentProcessingError:
        raise

    except Exception as error:
        raise DocumentProcessingError(
            f"Unable to process image: {error}"
        ) from error


def process_document(file_bytes, filename):
    """Main entry point for document processing."""

    if not file_bytes:
        raise DocumentProcessingError(
            "The uploaded file is empty."
        )

    if len(file_bytes) > 10 * 1024 * 1024:
        raise DocumentProcessingError(
            "File size exceeds the 10 MB limit."
        )

    extension = filename.lower().rsplit(".", 1)[-1]

    if extension == "pdf":
        return process_pdf(file_bytes, filename)

    elif extension in ["png", "jpg", "jpeg"]:
        return process_image(file_bytes, filename)

    else:
        raise DocumentProcessingError(
            "Unsupported file format. Upload PDF, PNG, or JPG."
        )
