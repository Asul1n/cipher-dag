from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union

class BasicParams(BaseModel):
    """ 基础分析参数 """
    algorithmName: str = Field(..., )