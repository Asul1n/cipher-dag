"""
模型导出器

支持导出 MILP 模型到多种格式。
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from loguru import logger


class ModelExporter:
    """模型导出器"""

    @staticmethod
    def export_milp_model(problem,
                          output_dir: str,
                          base_name: str,
                          formats: List[str] = None) -> Dict[str, str]:
        """
        导出 MILP 模型到多种格式

        Args:
            problem: PuLP 问题实例
            output_dir: 输出目录
            base_name: 基础文件名
            formats: 导出格式列表（'lp', 'mps', 'json'）

        Returns:
            Dict[str, str]: 导出的文件路径
        """
        if formats is None:
            formats = ['lp', 'mps']

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        exported_files = {}

        if 'lp' in formats:
            lp_file = output_path / f"{base_name}.lp"
            problem.writeLP(str(lp_file))
            exported_files['lp'] = str(lp_file)
            logger.info(f"已导出 LP 文件: {lp_file}")

        if 'mps' in formats:
            mps_file = output_path / f"{base_name}.mps"
            problem.writeMPS(str(mps_file))
            exported_files['mps'] = str(mps_file)
            logger.info(f"已导出 MPS 文件: {mps_file}")

        if 'json' in formats:
            json_file = output_path / f"{base_name}_model.json"
            model_data = {
                'variables': [v.name for v in problem.variables()],
                'constraints_count': len(problem.constraints),
                'objective': str(problem.objective),
                'status': problem.status,
            }
            with open(json_file, 'w') as f:
                json.dump(model_data, f, indent=2)
            exported_files['json'] = str(json_file)
            logger.info(f"已导出 JSON 文件: {json_file}")

        return exported_files

    @staticmethod
    def export_solution(solution: Dict[str, str],
                        output_path: str,
                        format: str = 'json') -> str:
        """
        导出解到文件

        Args:
            solution: 解字典
            output_path: 输出文件路径
            format: 格式（'json' 或 'txt'）

        Returns:
            str: 导出的文件路径
        """
        output_file = Path(output_path)

        if format == 'json':
            with open(output_file, 'w') as f:
                json.dump(solution, f, indent=2)
        elif format == 'txt':
            with open(output_file, 'w') as f:
                for var, value in solution.items():
                    f.write(f"{var} = {value}\n")

        logger.info(f"已导出解文件: {output_file}")
        return str(output_file)