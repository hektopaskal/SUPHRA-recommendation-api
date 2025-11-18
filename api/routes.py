#from hybrid_search.search import find_matching_rec
from io import BytesIO
from fastapi import APIRouter, HTTPException, Form, UploadFile, File
from api.custom_exceptions import DOIExtractionError, PDFDownloadError, PDFParseError, InvalidPDFError
from api.schemas import RecommendationSchema, ExtractionResponse, UrlRequest

from tip_generator.paper_class import Paper

from loguru import logger

#from hybrid_search.index import index_current_database

router = APIRouter()

@router.get("/")
async def root():
    return {"message": "SUPHRA Recommendation API is running."}

@router.post("/match")
async def match(request: str):
    try:
        #res = find_matching_rec(request)
        res = []  # Placeholder for actual matching logic
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        raise HTTPException(status_code=400, detail=f"Error processing PDF: {str(e)}")
    return(res)

@router.post("/extract/url", response_model=ExtractionResponse)
async def suggest_url(payload: UrlRequest):
    try:
        paper = await Paper.async_init_from_url(url=payload.url)
        paper = await Paper.build_paper(paper)
        response = await paper.async_to_api_schemas()
        logger.info(f"Paper processed: {paper.doi}")
    except PDFDownloadError as e:
        logger.warning(f"Error processing PDF: {e}")
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except PDFParseError as e:
        logger.error(f"Failed to parse PDF: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except InvalidPDFError as e:
        logger.error(f"Invalid PDF file: {e}")
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except DOIExtractionError as e:
        logger.error(f"Failed to extract DOI: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error processing PDF: {e}")
        raise HTTPException(status_code=500, detail="Unexpected server error")
    return(response)

@router.post("/extract/pdf", response_model=ExtractionResponse)
async def suggest_file(
    paper_id: str = Form(...),
    file: UploadFile = File(...),
):
    pdf_bytes = await file.read()
    try:
        paper = await Paper.async_init_from_pdf(pdf_stream=pdf_bytes)
        paper = await Paper.build_paper(paper)
        response = await paper.async_to_api_schemas()
        logger.info(f"Paper processed: {paper.doi}")
    except PDFDownloadError as e:
        logger.warning(f"Error processing PDF: {e}")
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except PDFParseError as e:
        logger.error(f"Failed to parse PDF: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except InvalidPDFError as e:
        logger.error(f"Invalid PDF file: {e}")
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except DOIExtractionError as e:
        logger.error(f"Failed to extract DOI: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error processing PDF: {e}")
        raise HTTPException(status_code=500, detail="Unexpected server error")
    return(response)
    
@router.post("/cluster/copmute")
async def compute_clusters():
    try:
        #await run_in_threadpool(index_current_database)
        pass  # Placeholder for actual clustering logic
    except Exception as e:
        logger.error(f"Error computing clusters: {e}")
        raise HTTPException(status_code=500, detail=f"Error computing clusters: {str(e)}")
    return {"message": "Clustering completed successfully."}    