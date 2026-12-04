# ============================================================
# AI MEDICAL CHATBOT ROUTER
# ============================================================

from typing import Any, Dict, List, Optional

<<<<<<< HEAD
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..database import get_db
from ..services.home_relief_service import build_chat_home_relief_context
from ..services.medical_chat_service import (
    generate_medical_response_with_sources,
)
=======
from fastapi import APIRouter, HTTPException, Depends, Depends, Depends
from pydantic import BaseModel, Field

from ..services.medical_chat_service import (
    generate_medical_response,
)
from ..database import get_db
from ..services.home_relief_service import build_chat_home_relief_context
from ..database import get_db
from ..services.home_relief_service import build_chat_home_relief_context
from ..database import get_db
from ..services.home_relief_service import build_chat_home_relief_context
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/medical-chat",
    tags=["Medical Chatbot"],
)


# ============================================================
# REQUEST SCHEMA
# ============================================================

class MedicalChatRequest(BaseModel):

    message: str = Field(
        ...,
        min_length=1,
        max_length=5000,
    )

    conversation: List[
        Dict[str, Any]
    ] = Field(
        default_factory=list
    )

    location: Optional[
        Dict[str, Any]
    ] = None


# ============================================================
# RESPONSE SCHEMA
# ============================================================

<<<<<<< HEAD
class MedicalSourceItem(BaseModel):

    document_id: Optional[str] = None

    document_title: Optional[str] = None

    topic_or_category: Optional[str] = None

    page_reference: Optional[int] = None


=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
class MedicalChatResponse(BaseModel):

    response: str

    safety_notice: str

    source: str

<<<<<<< HEAD
    sources: Optional[List[MedicalSourceItem]] = Field(default_factory=list)

=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5

# ============================================================
# CHAT ENDPOINT
# ============================================================

@router.post(
    "",
    response_model=MedicalChatResponse,
)
def medical_chat(
    payload: MedicalChatRequest,
    db = Depends(get_db),
):
    """
    Public citizen medical-information endpoint.

    This endpoint intentionally does NOT require JWT
    authentication.

    It provides general educational medical information
    and does not provide:

    - diagnosis
    - prescriptions
    - medication dosage
    - personalized treatment plans
    """

    # --------------------------------------------------------
    # Validate message
    # --------------------------------------------------------

    message = payload.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Please enter a medical question.",
        )

    # --------------------------------------------------------
    # Generate AI response
    # --------------------------------------------------------

    try:

        home_relief_context = build_chat_home_relief_context(db, message)

<<<<<<< HEAD
        result = generate_medical_response_with_sources(
=======
        response = generate_medical_response(
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
            message=message,
            conversation=payload.conversation,
            location=payload.location,
            home_relief_context=home_relief_context,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception as exc:

        print(
            "Medical chatbot router error:",
            exc,
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "The medical chatbot could not "
                "process your request right now."
            ),
        )

    # --------------------------------------------------------
    # Return response
    # --------------------------------------------------------

    return MedicalChatResponse(
<<<<<<< HEAD
        response=result["response"],
=======
        response=response,
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5

        safety_notice=(
            "This chatbot provides general medical "
            "information and does not provide diagnosis, "
            "prescriptions, dosage instructions or "
            "personalized treatment."
        ),

        source=(
            "AI Medical Information Assistant"
        ),
<<<<<<< HEAD

        sources=result.get("sources", []),
=======
>>>>>>> fe0407c8ffe7eea519a2a2fe489a0a3a634582d5
    )