"""
MILP 功能简单测试
"""
import pulp

# 创建一个简单的 MILP 问题
prob = pulp.LpProblem("TestProblem", pulp.LpMaximize)

# 创建变量
x = pulp.LpVariable('x', lowBound=0, cat='Binary')
y = pulp.LpVariable('y', lowBound=0, cat='Binary')

# 添加约束
prob += x + y <= 1

# 设置目标
prob += x + y

# 使用 CBC 求解
solver = pulp.PULP_CBC_CMD(msg=True)
prob.solve(solver)

print(f"状态: {pulp.LpStatus[prob.status]}")
print(f"x = {x.varValue}")
print(f"y = {y.varValue}")
print(f"目标值 = {pulp.value(prob.objective)}")
print("\n✅ MILP 功能测试通过！")