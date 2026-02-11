import time
from loguru import logger
from tip_generator.paper_class import Paper
from api.schemas import ExtractionResponse, JobStatusEnum, JOBS, JobInfo 
from api.custom_exceptions import (
    DOIExtractionError,
    PDFDownloadError,
    PDFFetchForbiddenError,
    PDFParseError,
    SemanticScholarError,
    OpenAIError,
    InvalidPDFError,
)
from api.schemas import PDF_EXTRACTION_STEPS

def set_job_info(job_id: str, status: JobStatusEnum, message: str = "") -> None:
    job = JOBS.get(job_id)
    if not job:
        logger.error(f"Job ID {job_id} not found when trying to set status.")
        return

    job.status = status
    job.message = message
    job.steps = PDF_EXTRACTION_STEPS

def next_job_step(job_id: str) -> None:
    job = JOBS.get(job_id)
    if job and job.steps:
        current_index = job.current
        if current_index < len(job.steps):
            JOBS[job_id].current = current_index + 1
            JOBS[job_id].message = job.steps[current_index]


async def process_pdf_job(job_id: str, pdf_bytes: bytes) -> ExtractionResponse:
    # initial state
    set_job_info(job_id, JobStatusEnum.running, "Extracting text from PDF stream...")

    try:
        # 1) Create Paper from PDF
        next_job_step(job_id)
        paper = await Paper.async_init_from_pdf(pdf_stream=pdf_bytes)
        

        # 2) Add metadata
        next_job_step(job_id)
        await paper.async_add_meta_data()

        # 3) Generate recommendations
        next_job_step(job_id)
        await paper.async_generate_recommendations()

        # 4) Build API response
        next_job_step(job_id)
        response = await paper.async_to_api_schemas()

        # 5) Done
        JOBS[job_id].results = response       
        set_job_info(job_id, JobStatusEnum.done, "Paper processed successfully.")
        logger.info(f"Job {job_id} completed successfully.")
        #await finish_pdf_job(job_id, response)
        return response
        

    except PDFDownloadError as e:
        set_job_info(job_id, JobStatusEnum.failed, f"Error processing PDF: {e}")
        logger.error(f"Error processing PDF: {e}")
    except PDFParseError as e:
        set_job_info(job_id, JobStatusEnum.failed, f"Failed to parse PDF: {e}")
        logger.error(f"Failed to parse PDF: {e}")
    except InvalidPDFError as e:
        set_job_info(job_id, JobStatusEnum.failed, f"Invalid PDF file: {e}")
        logger.error(f"Invalid PDF file: {e}")
    except DOIExtractionError as e:
        set_job_info(job_id, JobStatusEnum.failed, f"Failed to extract DOI: {e}")
        logger.error(f"Failed to extract DOI: {e}")
    except SemanticScholarError as e:
        set_job_info(job_id, JobStatusEnum.running, f"Metadata fetch failed: {e}")
        logger.warning(f"Metadata fetch failed: {e}")
    except OpenAIError as e:
        set_job_info(job_id, JobStatusEnum.failed, f"Recommendation generation failed: {e}")
        logger.error(f"Recommendation generation failed: {e}")
    except Exception as e:
        set_job_info(job_id, JobStatusEnum.failed, "Unexpected server error")
        logger.exception(f"Unexpected error processing PDF: {e}")

async def finish_pdf_job(job_id: str, response: ExtractionResponse) -> None:
    JOBS[job_id].results = response
    time.sleep(15.0)
    JOBS.pop(job_id, None)