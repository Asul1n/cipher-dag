from typing import List, Dict, Any
from pydantic import BaseModel
from collections import deque, defaultdict

class AnfNode(BaseModel):
    id: str
    name: str
    type: str
    props: Dict[str, Any]
    inputNames: List[str]

class AnfPayload(BaseModel):
    nodes: List[AnfNode]
    variables: List[str]