# sage-engine/worker.py
import os
import json
import redis
from sage.all import *
from core.operators import SageOperatorRegistry
from core.strategies import AnfNormalStrategy, DatfStrategy

class SageWorker:
    def __init__(self):
        host = os.getenv("REDIS_HOST", "172.17.0.1") 
        self.redis = redis.Redis(host=host, port=6379, db=0, decode_responses=True)
        self.strategies = {
            "normal": AnfNormalStrategy(),
            "datf": DatfStrategy()
        }

    def process_task(self, task):
        variables = task["variables"]
        instructions = task["instructions"]
        target_node = task["target_node"]
        mode = task.get("mode", "normal")

        # 1. 初始化环境
        R = BooleanPolynomialRing(len(variables), variables)
        node_results = {}

        # 2. 构造电路 (基于算子注册器)
        for item in instructions:
            n_id = item["node_id"]
            instr = item["instruction"]
            handler = SageOperatorRegistry.get_handler(instr["op"])
            if handler:
                node_results[n_id] = handler(instr, node_results, R)

        # 3. 执行分析 (基于策略模式)
        strategy = self.strategies.get(mode, self.strategies["normal"])
        final_poly = node_results.get(target_node, R(0))
        
        analysis_res = strategy.run(final_poly, node_results, task, R)
        
        # 4. 封装响应 (适配前端 useAnfAnalysis.ts 字段)
        return {
            "status": "success",
            "task_id": task["task_id"],
            **analysis_res
        }

    def start(self):
        print("🚀 Sage Worker 2.0 (Plug-in Architecture) Started")
        while True:
            _, data = self.redis.brpop("analysis_tasks")
            task = json.loads(data)
            result = self.process_task(task)
            self.redis.set(f"result:{task['task_id']}", json.dumps(result), ex=3600)

if __name__ == "__main__":
    SageWorker().start()