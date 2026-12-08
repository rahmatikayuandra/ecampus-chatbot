
import os

from pypdf import PdfReader
from docx import Document


def extract_pdf(file_path):
    """
    Membaca teks dari setiap halaman PDF.
    Nomor halaman dipertahankan agar sumber teks bisa dilacak.
    """

    reader = PdfReader(file_path)

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        page_text = page.extract_text() or ""

        extracted_pages.append(
            f"[Halaman {page_number}]\n{page_text.strip()}"
        )

    return "\n\n".join(extracted_pages).strip()


def extract_docx(file_path):
    """
    Membaca paragraf dan tabel dari dokumen DOCX.
    """

    document = Document(file_path)

    content = []

    # Membaca paragraf
    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if text:
            content.append(text)

    # Membaca isi tabel
    for table in document.tables:

        for row in table.rows:

            row_content = [
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            ]

            if row_content:
                content.append(" | ".join(row_content))

    return "\n\n".join(content).strip()


def extract_txt(file_path):
    """
    Membaca dokumen TXT dengan beberapa kemungkinan encoding.
    """

    encodings = ["utf-8-sig", "utf-8", "cp1252"]

    for encoding in encodings:

        try:
            with open(
                file_path,
                "r",
                encoding=encoding
            ) as file:

                return file.read().strip()

        except UnicodeDecodeError:
            continue

    raise ValueError(
        "Encoding dokumen TXT tidak dapat dikenali."
    )


def extract_document(file_path, source_type):
    """
    Memilih fungsi ekstraksi berdasarkan jenis dokumen.
    """

    if not os.path.isfile(file_path):
        raise FileNotFoundError(
            "File sumber informasi tidak ditemukan."
        )

    if source_type == "pdf":
        text = extract_pdf(file_path)

    elif source_type == "docx":
        text = extract_docx(file_path)

    elif source_type == "txt":
        text = extract_txt(file_path)

    else:
        raise ValueError(
            "Jenis dokumen tidak didukung."
        )

    return text
