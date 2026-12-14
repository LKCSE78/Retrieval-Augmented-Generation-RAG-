
import json
import hashlib
import logging

from pathlib import Path
from typing import Optional

import fitz
from docx import Document

from config import RAW_DATA_DIR, PROCESSED_DATA_DIR


# ----------------------------------
# Logging configuration
# ----------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)


class DocumentIngestion:

    SUPPORTED_FORMATS = {
        ".pdf",
        ".docx",
        ".txt"
    }

    def __init__(self):

        self.raw_dir = RAW_DATA_DIR
        self.processed_dir = PROCESSED_DATA_DIR

        self.raw_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.processed_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    # ----------------------------------
    # Generate stable document ID
    # ----------------------------------

    def generate_document_id(self, file_path):

        sha256 = hashlib.sha256()

        with open(file_path, "rb") as file:

            for block in iter(
                lambda: file.read(65536),
                b""
            ):
                sha256.update(block)

        return sha256.hexdigest()

    # ----------------------------------
    # Create structured record
    # ----------------------------------

    def create_record(
        self,
        document_id,
        text,
        source,
        file_type,
        page=None,
        page_count=None
    ):

        return {
            "document_id": document_id,
            "text": text,
            "metadata": {
                "source": source,
                "file_type": file_type,
                "page": page,
                "page_count": page_count,
                "char_count": len(text)
            }
        }

    # ----------------------------------
    # PDF extraction
    # ----------------------------------

    def extract_pdf(
        self,
        file_path,
        document_id
    ):

        records = []

        with fitz.open(file_path) as pdf:

            if pdf.needs_pass:
                raise ValueError(
                    "Password-protected PDF"
                )

            total_pages = len(pdf)

            for page_number, page in enumerate(
                pdf,
                start=1
            ):

                text = page.get_text(
                    "text",
                    sort=True
                )

                if not text.strip():

                    logger.warning(
                        "No extractable text on page %s: %s",
                        page_number,
                        file_path.name
                    )

                    continue

                record = self.create_record(
                    document_id=document_id,
                    text=text,
                    source=file_path.name,
                    file_type="pdf",
                    page=page_number,
                    page_count=total_pages
                )

                records.append(record)

        return records

    # ----------------------------------
    # DOCX extraction
    # ----------------------------------

    def extract_docx(
        self,
        file_path,
        document_id
    ):

        document = Document(file_path)

        content = []

        # Extract paragraphs
        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:
                content.append(text)

        # Extract tables
        for table in document.tables:

            for row in table.rows:

                cells = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                content.append(
                    " | ".join(cells)
                )

        full_text = "\n".join(content)

        if not full_text.strip():

            raise ValueError(
                "DOCX contains no extractable text"
            )

        return [
            self.create_record(
                document_id=document_id,
                text=full_text,
                source=file_path.name,
                file_type="docx",
                page=None
            )
        ]

    # ----------------------------------
    # TXT extraction
    # ----------------------------------

    def extract_txt(
        self,
        file_path,
        document_id
    ):

        text = None

        # Handle common text encodings
        for encoding in [
            "utf-8-sig",
            "utf-8",
            "cp1252"
        ]:

            try:

                text = file_path.read_text(
                    encoding=encoding
                )

                break

            except UnicodeDecodeError:
                continue

        if text is None:

            raise ValueError(
                "Unsupported text encoding"
            )

        if not text.strip():

            raise ValueError(
                "TXT file is empty"
            )

        return [
            self.create_record(
                document_id=document_id,
                text=text,
                source=file_path.name,
                file_type="txt",
                page=None
            )
        ]

    # ----------------------------------
    # Automatic document ingestion
    # ----------------------------------

    def ingest_file(self, file_path):

        file_path = Path(file_path)

        if not file_path.is_file():

            raise FileNotFoundError(
                f"File not found: {file_path}"
            )

        extension = file_path.suffix.lower()

        if extension not in self.SUPPORTED_FORMATS:

            raise ValueError(
                f"Unsupported format: {extension}"
            )

        document_id = self.generate_document_id(
            file_path
        )

        logger.info(
            "Ingesting: %s",
            file_path.name
        )

        if extension == ".pdf":

            records = self.extract_pdf(
                file_path,
                document_id
            )

        elif extension == ".docx":

            records = self.extract_docx(
                file_path,
                document_id
            )

        else:

            records = self.extract_txt(
                file_path,
                document_id
            )

        if not records:

            raise ValueError(
                "No extractable text found"
            )

        logger.info(
            "Extracted %s records from %s",
            len(records),
            file_path.name
        )

        return records

    # ----------------------------------
    # Batch ingestion
    # ----------------------------------

    def ingest_directory(self):

        all_records = []

        files = sorted(
            file for file in self.raw_dir.iterdir()
            if file.is_file()
            and file.suffix.lower()
            in self.SUPPORTED_FORMATS
        )

        if not files:

            logger.warning(
                "No supported documents found"
            )

            return []

        for file_path in files:

            try:

                records = self.ingest_file(
                    file_path
                )

                all_records.extend(records)

            except Exception as error:

                logger.error(
                    "Failed to process %s: %s",
                    file_path.name,
                    error
                )

        return all_records

    # ----------------------------------
    # Save extracted records
    # ----------------------------------

    def save_records(self, records):

        output_file = (
            self.processed_dir
            / "ingested_documents.jsonl"
        )

        with open(
            output_file,
            "w",
            encoding="utf-8"
        ) as file:

            for record in records:

                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False
                    ) + "\n"
                )

        logger.info(
            "Saved %s records to %s",
            len(records),
            output_file
        )

        return output_file


# ----------------------------------
# Run ingestion engine
# ----------------------------------

if __name__ == "__main__":

    ingestion = DocumentIngestion()

    records = ingestion.ingest_directory()

    if records:

        output = ingestion.save_records(
            records
        )

        print("\nINGESTION COMPLETED")

        print("Total records:", len(records))

        print("Output:", output)

        for record in records[:3]:

            print("\nSource:",
                  record["metadata"]["source"])

            print("Page:",
                  record["metadata"]["page"])

            print("Characters:",
                  record["metadata"]["char_count"])

            print("Preview:",
                  record["text"][:200])

    else:

        print("No documents were successfully ingested.")
