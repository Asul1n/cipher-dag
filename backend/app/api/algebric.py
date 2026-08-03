import uuid
import json
import redis
from fastapi import APIRouter, HTTPException, Depends
from schemas.anf_model import AnfPayload
from services.analyzer.AnfAnalyzer import AnfAnalyzer # 此时的 AnfAnalyzer 已经是你重构后的任务描述版

router = APIRouter()

# 建议：通过依赖注入获取 Redis 连接
def get_redis():
    # 注意：如果在 Docker Compose 中，host 应为 "redis"
    import os
    host = os.getenv("REDIS_HOST", "127.0.0.1") 
    port = int(os.getenv("REDIS_PORT", 6379))
    
    return redis.Redis(host=host, port=port, db=0, decode_responses=True)

@router.post("/algebric")
async def analyze_bias_endpoint(payload: AnfPayload, r: redis.Redis = Depends(get_redis)):
    try:
        # 1. 生成唯一的任务 ID
        task_id = str(uuid.uuid4())
        
        # 2. 使用重构后的 AnfAnalyzer 生成 Sage 任务描述包
        # 此时 AnfAnalyzer 内部会调用 VariableManager 整理变量顺序
        analyzer = AnfAnalyzer(payload)
        task_packet = analyzer.generate_sage_task()
        
        # 3. 补充任务元数据
        task_packet["task_id"] = task_id
        task_packet["mode"] = getattr(payload, "mode", "normal") # 支持切换 normal/datf
        
        # 4. 推入 Redis 任务队列
        # 使用 rpush 配合 Worker 的 brpop 实现生产者消费者模型
        r.rpush("analysis_tasks", json.dumps(task_packet))
        
        # 5. 立即返回成功，告知前端任务已排队
        # 适配前端 useAnfAnalysis.ts 的判断逻辑
        return {
            "status": "success",
            "task_id": task_id,
            "message": "Task has been queued for Sage-Engine"
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail={"status": "error", "message": str(e)})