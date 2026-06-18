# BankAgent Engine Operator SDK - MultiModalParser Operator

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging

from ..base_operator import BaseOperator, OperatorInput, OperatorOutput, FallbackType
from ..registry import register_operator
from ..schemas import MultiModalParserInput, MultiModalParserResult
from ...utils.deepseek_client import get_deepseek_client
from ...utils.ocr_client import get_ocr_client
from ...prompts import get_prompt

logger = logging.getLogger(__name__)


@register_operator
class MultiModalParser(BaseOperator):
    """
    MultiModalParser - Document parsing expert operator.

    Handles:
    - Document classification (Invoice, Bill of Lading, etc.)
    - OCR text extraction (with confidence scoring)
    - Named Entity Recognition (NER)
    - Table restoration

    Input formats:
    - File path (.png, .jpg, .jpeg, .pdf) -> OCR processing
    - Plain text -> Direct processing
    """
    name = "MultiModalParser"
    version = "1.0.0"
    description = "Document classification, OCR, NER, and table restoration"

    # Supported image extensions
    IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf"}

    def __init__(self):
        self.llm = get_deepseek_client()
        self.ocr_client = get_ocr_client()
        self.prompt_template = get_prompt(operator_name="MultiModalParser")

    def _is_image_file(self, path: str) -> bool:
        """Check if path is an image/PDF file"""
        return Path(path).suffix.lower() in self.IMAGE_EXTENSIONS

    async def _extract_text(
        self,
        document: str
    ) -> tuple[str, float, Dict[str, Any]]:
        """
        Extract text from document input.

        Args:
            document: File path or plain text

        Returns:
            Tuple of (text, ocr_confidence, metadata)
        """
        metadata = {}

        if self._is_image_file(document):
            # File path -> OCR
            logger.info(f"🖼️ Image file detected, using OCR: {document}")
            ocr_result = await self.ocr_client.extract_text(document)
            text = ocr_result.text
            ocr_confidence = ocr_result.confidence
            metadata["ocr_provider"] = ocr_result.provider
            metadata["ocr_pages"] = ocr_result.pages
            metadata["source_file"] = document
            logger.info(
                f"   OCR provider: {ocr_result.provider}, "
                f"Confidence: {ocr_confidence:.1f}%"
            )
        else:
            # Check if it's a file path (e.g., .md, .txt files)
            doc_path = Path(document)
            if doc_path.exists() and doc_path.is_file():
                # Read file content
                logger.info(f"📄 Text file detected, reading: {document}")
                try:
                    with open(doc_path, "r", encoding="utf-8") as f:
                        text = f.read()
                    ocr_confidence = 100.0
                    metadata["ocr_provider"] = "file_read"
                    metadata["source_file"] = str(doc_path)
                    logger.info(f"   File read successfully (length: {len(text)} chars)")
                except Exception as e:
                    logger.error(f"   Failed to read file: {e}")
                    text = document
                    ocr_confidence = 0.0
                    metadata["ocr_provider"] = "error"
                    metadata["error"] = str(e)
            else:
                # Plain text (direct input)
                text = document
                ocr_confidence = 100.0
                metadata["ocr_provider"] = "none"
                logger.info(f"📝 Plain text input (length: {len(text)} chars)")

        return text, ocr_confidence, metadata

    async def execute(self, input_data: OperatorInput) -> OperatorOutput:
        """Execute document parsing"""
        try:
            # Get document from input
            # Support both single document and document list
            document = input_data.payload.get("document", "")
            documents_list = input_data.payload.get("documents", [])

            # Convert single document to list format
            if document and not documents_list:
                documents_list = [{"path": document}]

            if not documents_list:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No document provided"},
                    confidence=0.0,
                    fallback_type=FallbackType.HARD,
                )

            logger.info(f"📄 Processing {len(documents_list)} document(s)")

            # Process all documents
            all_results = []
            combined_text = ""
            total_ocr_confidence = 0.0
            all_entities = []
            document_types = []

            for idx, doc_info in enumerate(documents_list):
                logger.info(f"   [{idx+1}/{len(documents_list)}] Processing document...")

                # Get document path
                if isinstance(doc_info, dict):
                    doc_path = doc_info.get("path", doc_info.get("filename", ""))
                else:
                    doc_path = str(doc_info)

                # Extract text from this document
                text, ocr_confidence, metadata = await self._extract_text(doc_path)

                # Accumulate OCR confidence
                total_ocr_confidence += ocr_confidence

                # Combine texts with separator
                if idx > 0:
                    combined_text += "\n\n" + "=" * 50 + "\n\n"
                combined_text += f"[{metadata.get('source_file', doc_path)}]\n{text}"

                # Collect metadata
                all_results.append({
                    "file": doc_path,
                    "text": text,
                    "confidence": ocr_confidence,
                    "metadata": metadata
                })

            # Calculate average OCR confidence
            avg_ocr_confidence = total_ocr_confidence / len(documents_list) if documents_list else 0.0

            logger.info(f"   Total documents processed: {len(documents_list)}")
            logger.info(f"   Average OCR confidence: {avg_ocr_confidence:.1f}%")
            logger.info(f"   Combined text length: {len(combined_text)} chars")

            # Validate extracted text
            if not combined_text.strip():
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": "No text extracted from documents"},
                    confidence=avg_ocr_confidence,
                    fallback_type=FallbackType.HARD if avg_ocr_confidence < 60 else FallbackType.SOFT,
                )

            # Call LLM with combined text
            response = await self.llm.generate(
                prompt=self.prompt_template,
                variables={"document_text": combined_text},
                response_format="json",
                operator_name=self.name,
            )

            # Parse result
            try:
                # Check if response is already a dict (from DeepSeekClient) or needs parsing
                if isinstance(response, dict):
                    result = response
                elif isinstance(response, str):
                    result = json.loads(response)
                else:
                    result = {"error": f"Unexpected response type: {type(response)}"}

                # Add multi-document metadata to result
                result["documents_processed"] = len(documents_list)
                result["individual_results"] = all_results
                result["average_ocr_confidence"] = avg_ocr_confidence

                # Combine OCR confidences (use the lower of OCR extraction and LLM result)
                llm_ocr_confidence = result.get("average_ocr_confidence", result.get("ocr_confidence", 100.0))
                combined_confidence = min(avg_ocr_confidence, llm_ocr_confidence)

                # Prepare OCR metadata for audit log
                combined_ocr_metadata = {
                    "documents_processed": len(documents_list),
                    "average_ocr_confidence": avg_ocr_confidence,
                    "individual_results": all_results,
                    "llm_ocr_confidence": llm_ocr_confidence,
                    "combined_confidence": combined_confidence,
                }

                # Check if hard fallback should be triggered
                if self.should_trigger_hard_fallback(ocr_confidence=combined_confidence):
                    return OperatorOutput(
                        task_id=input_data.task_id,
                        trace_id=input_data.trace_id,
                        result=result,
                        confidence=combined_confidence,
                        fallback_type=FallbackType.HARD,
                        cited_rules=["OCR_CONFIDENCE_THRESHOLD"],
                        audit_log=combined_ocr_metadata,
                    )

                # Merge OCR metadata into result
                result.setdefault("ocr_details", {}).update(combined_ocr_metadata)

                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result=result,
                    confidence=combined_confidence,
                    fallback_type=FallbackType.NONE,
                    cited_rules=["UCP600", "ISBP745"],
                    audit_log=combined_ocr_metadata,
                )

            except json.JSONDecodeError as e:
                return OperatorOutput(
                    task_id=input_data.task_id,
                    trace_id=input_data.trace_id,
                    result={"error": f"Failed to parse LLM response: {e}"},
                    confidence=0.0,
                    fallback_type=FallbackType.SOFT,
                )

        except Exception as e:
            logger.error(f"MultiModalParser execution error: {e}")
            raise
