try:
    from langchain_core.documents import Document
except ImportError:
    class Document:
        def __init__(self, page_content, metadata):
            self.page_content = page_content
            self.metadata = metadata

from metadata_utils import augment_document_metadata
from splitter import split_documents


def test_english_paper_metadata_and_chunk_header():
    doc = Document(
        page_content=(
            "Abstract. This paper studies transformer attention for machine learning. "
            "The method improves retrieval augmented generation in higher education."
        ),
        metadata={"source": "Transformer_RAG_research_paper.pdf", "type": "pdf", "page": 1},
    )

    augment_document_metadata(doc, doc.metadata["source"])
    chunks = split_documents([doc])

    assert doc.metadata["language"] == "en"
    assert doc.metadata["resource_type"] == "paper"
    assert doc.metadata["level"] == "higher_ed"
    assert doc.metadata["course"] == "Machine Learning"
    assert doc.metadata["topic"] == "Transformer"
    assert "language=en" in chunks[0].page_content
    assert "资料类型=paper" in chunks[0].page_content


def test_english_lecture_note_metadata():
    doc = Document(
        page_content=(
            "Lecture 3 notes: gradient descent minimizes a loss function by iteratively "
            "updating model parameters in the negative gradient direction."
        ),
        metadata={"source": "Machine_Learning_Lecture_Gradient_Descent.docx", "type": "docx"},
    )

    augment_document_metadata(doc, doc.metadata["source"])

    assert doc.metadata["language"] == "en"
    assert doc.metadata["resource_type"] == "lecture_note"
    assert doc.metadata["level"] == "higher_ed"
    assert doc.metadata["course"] == "Machine Learning"
    assert doc.metadata["topic"] == "Gradient Descent"


def test_english_lab_report_metadata():
    doc = Document(
        page_content=(
            "Air Conditioning Cooling Capacity Test Report. "
            "The experiment measures cooling capacity and evaluates HVAC performance."
        ),
        metadata={"source": "Cooling_Capacity_Test_Report.docx", "type": "docx"},
    )

    augment_document_metadata(doc, doc.metadata["source"])

    assert doc.metadata["language"] == "en"
    assert doc.metadata["resource_type"] == "lab_report"
    assert doc.metadata["level"] == "higher_ed"
    assert doc.metadata["course"] == "HVAC"
    assert doc.metadata["topic"] == "Cooling Capacity"


def test_english_lab_report_gets_retrieval_aliases_in_chunk_header():
    doc = Document(
        page_content=(
            "Air Conditioning Cooling Capacity Test Report. "
            "Experiment steps include checking the test bench, measuring airflow, "
            "and calculating cooling capacity."
        ),
        metadata={"source": "Cooling_Capacity_Test_Report.docx", "type": "docx"},
    )

    augment_document_metadata(doc, doc.metadata["source"])
    chunks = split_documents([doc])

    aliases = doc.metadata["retrieval_aliases"]
    assert "\u5236\u51b7\u91cf" in aliases
    assert "\u5b9e\u9a8c\u62a5\u544a" in aliases
    assert "\u5b9e\u9a8c\u6b65\u9aa4" in aliases
    assert "cooling capacity" in aliases
    assert "\u68c0\u7d22\u522b\u540d" in chunks[0].page_content
    assert "\u5236\u51b7\u91cf" in chunks[0].page_content


def test_english_lab_handbook_metadata():
    doc = Document(
        page_content=(
            "Experimental Handbook for Nozzle Characteristics Testing. "
            "The procedure measures flow rate and pressure parameters."
        ),
        metadata={"source": "Experimental Handbook for Nozzle Characteristics Testing.pdf", "type": "pdf"},
    )

    augment_document_metadata(doc, doc.metadata["source"])

    assert doc.metadata["language"] == "en"
    assert doc.metadata["resource_type"] == "lab_handbook"
    assert doc.metadata["level"] == "higher_ed"
    assert doc.metadata["course"] == "Fluid Mechanics"
    assert doc.metadata["topic"] == "Nozzle Characteristics"


def test_english_lab_handbook_gets_retrieval_aliases():
    doc = Document(
        page_content=(
            "Experimental Handbook for Nozzle Characteristics Testing. "
            "The procedure measures flow rate and pressure parameters."
        ),
        metadata={"source": "Experimental Handbook for Nozzle Characteristics Testing.pdf", "type": "pdf"},
    )

    augment_document_metadata(doc, doc.metadata["source"])

    aliases = doc.metadata["retrieval_aliases"]
    assert "\u55b7\u5634" in aliases
    assert "\u5b9e\u9a8c\u6307\u5bfc\u4e66" in aliases
    assert "\u6d4b\u91cf\u53c2\u6570" in aliases
    assert "nozzle characteristics" in aliases
