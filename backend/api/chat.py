from fastapi import APIRouter
from pydantic import BaseModel
from rag.pipeline import ask

router = APIRouter(prefix="/chat", tags=["chats"])

class ChatRequest(BaseModel):
    question: str
    session_id: str

@router.post("/")
def chat(request: ChatRequest):
    answer = ask(request.question, session_id=request.session_id)
    return answer
