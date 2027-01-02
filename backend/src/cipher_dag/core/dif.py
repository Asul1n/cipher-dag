import sys
from .root import Root
from collections import Counter
import subprocess
import re

class Difference(Root):
    def __init__(
        self,
        Blocksize,
        Round,
        Branch_number,
        Sbox_bit,
        Sbox_content,
        Matrix,
        NonlinearType,
    ):
        super().__init__(
            Blocksize,
            Round,
            Branch_number,
            Sbox_bit,
            Sbox_content,
            Matrix,
            NonlinearType,
        )
        self.Round = Round
        self.Blocksize = Blocksize
        self.Branch_number = Branch_number
        self.Sbox_bit = Sbox_bit
        self.Sbox_content = Sbox_content
        self.Matrix = Matrix
        self.NonlinearType = NonlinearType
        self.HalfofBlocksize = self.Blocksize // 2
        self.QuarterBlocksize = self.Blocksize // 4
        self.HalfofQuarterBlocksize = self.Blocksize // 8
        self.sum = []
        self.sum1 = []
        self.all_round_status = []

        # 变量定义区

    def __getattr__(self, name):
        """
        动态查找并生成 inputX_At_Round 和 outputX_At_Round 方法。
        解决了 Branch_number > 4 时缺少对应方法的 Attribute Error。
        """
        if name.startswith("input") and name.endswith("_At_Round"):
            # 提取分支编号 X
            try:
                branch_index = int(name[5:name.index('_At_Round')])
            except ValueError:
                # 如果格式不对，抛出常规 AttributeError
                raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
            
            # 检查分支编号是否超出设定的 Branch_number
            if branch_index > self.Branch_number:
                 raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'. Branch index {branch_index} requested but Branch_number is {self.Branch_number}.")

            def dynamic_input_accessor(r):
                assert r >= 1
                return f"input{branch_index}_r{r}"
            
            # 将新方法绑定到实例，防止下次再次查找
            setattr(self, name, dynamic_input_accessor)
            return dynamic_input_accessor
            
        elif name.startswith("output") and name.endswith("_At_Round"):
            # 提取分支编号 X
            try:
                branch_index = int(name[6:name.index('_At_Round')])
            except ValueError:
                raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")

            def dynamic_output_accessor(r):
                assert r >= 1
                return f"output{branch_index}_r{r}"
            
            # 将新方法绑定到实例
            setattr(self, name, dynamic_output_accessor)
            return dynamic_output_accessor

        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute")

    def Zonggeshu_FullRound(self):
        return "zonggeshu"

    def BVXOR(self, input1, input2, output):
        constraint = []
        constraint += [
            f"ASSERT({'{0} = BVXOR({1}, {2})'.format(output, input1, input2)});"
        ]

        return constraint

    def Permutation(self, inP, outP):  # 比特级置换
        inP_array = [
            "{0}_{1}".format(inP, i)
            for i in range(self.Blocksize // self.Branch_number - 1, -1, -1)
        ]  # 这些在DESL_Feistel_Linear类里的getVars函数里面都设置为了1bit的变量
        outP_array = super().DIF_Matrix_mul(inP_array)
        inP_cascade = "@".join(inP_array)
        outP_cascade = "@".join(outP_array)

        constraint = [f"ASSERT({'{0}'.format(inP) + '= {0}'.format(inP_cascade)});"]
        constraint += [f"ASSERT({'{0}'.format(outP) + '= {0}'.format(outP_cascade)});"]

        return constraint

    def equal(self, inEqual, outEqual):
        constraint = [f"ASSERT({'{0}'.format(outEqual) + ' = {0}'.format(inEqual)});"]

        return constraint

    def shift(self, A, num):
        if num != 0:
            return "({0} << {1})[{2}:0]".format(
                A, num, int(self.Blocksize / self.Branch_number - 1)
            )
        else:
            return "{0}".format(A)

    # def modulo_addition(self, In1, In2, Out1, w_vec, w_val): 
    #     constraint = []
    #     bit_width = int(self.Blocksize // self.Branch_number) # 例如 32

    #     # 1. 差分传播约束 (保留你的原始约束，假设它是正确的模型)
    #     propagation_constraint = "ASSERT(((" \
    #         + self.Xor("~" + self.shift(In1, 1), self.shift(In2, 1)) \
    #         + " & " \
    #         + self.Xor("~" + self.shift(In1, 1), self.shift(Out1, 1)) \
    #         + ") & (" \
    #         + self.Xor(In1, self.Xor(In2, self.Xor(Out1, self.shift(In2, 1)))) \
    #         + ")) = 0bin" \
    #         + "0" * bit_width \
    #         + ");"
        
    #     constraint.append(propagation_constraint)

    #     # 2. 权重约束 (Weight Constraint)
        
    #     # 🌟 核心修复: 使用 w_vec (进位向量) 计算权重
    #     # 假设权重 W 是进位差分向量 w_vec 的汉明重量。
    #     sum_terms = [f"BVZEXT(16, {w_vec}[{i}:{i}])" for i in range(bit_width)]
        
    #     # 构造 BVPLUS 求和约束
    #     sum_str = f"ASSERT({w_val} = BVPLUS(16, {', '.join(sum_terms)}));"
    #     constraint.append(sum_str)
        
    #     # ⚠️ 警告: 你的传播约束和 w_vec 之间缺乏显式连接。
    #     # 如果你的传播约束足够强大，能够隐式确定 w_vec 的值，那么这个模型是完整的。
    #     # 否则，你可能需要添加额外的约束来连接 In1, In2, Out1 和 w_vec。
    #     # 但我们先假设现有传播约束是正确的，并修正权重计算源。
        
    #     return constraint
    
    def Weight(self, L_in, R_in, L_out, zhi, p_weight_var):
        constraint = []
        constraint += [
            "ASSERT("
            + zhi
            + "= ~("
            + self.Xor("~" + L_in, R_in)
            + "&"
            + self.Xor("~" + L_in, L_out)
            + "));"
        ]

        width = self.Blocksize // self.Branch_number
        sum_str = f"ASSERT({p_weight_var} = BVPLUS(16"
        
        for j in range(width):
            slice_str = f", 0bin{'0'*15}@{zhi}[{j}:{j}]"
            sum_str += slice_str            
        sum_str += "));"
        
        constraint.append(sum_str)
        
        return constraint
    
    def modulo_addition(self, In1, In2, Out1, weight_vec_var=None, weight_val_var=None):  # In1和In2是两个输入差分，Out1是输出差分
        constraint = [
            "ASSERT((("
            + self.Xor("~" + self.shift(In1, 1), self.shift(In2, 1))
            + " & "
            + self.Xor("~" + self.shift(In1, 1), self.shift(Out1, 1))
            + ") & ("
            + self.Xor(In1, self.Xor(In2, self.Xor(Out1, self.shift(In2, 1))))
            + ")) = 0bin"
            + "0" * int(self.Blocksize // self.Branch_number)
            + ");"
        ]
        # return 'ASSERT(((' + self.Xor('~' + self.shift(In1, 1), self.shift(In2, 1)) + ' & ' + self.Xor('~' + self.shift(
        #     In1, 1), self.shift(Out1, 1)) + ') & (' + self.Xor(In1, self.Xor(In2, self.Xor(Out1, self.shift(In2, 1)))) + ')) = 0bin' + '0' * int(self.Blocksize//self.Branch_number) + ');'
        if weight_vec_var and weight_val_var:
            w_constraints = self.Weight(
                self.shift(In1, 1), 
                self.shift(In2, 1), 
                self.shift(Out1, 1), 
                weight_vec_var,
                weight_val_var
            )
            constraint.extend(w_constraints)
        
        return constraint

    def p_layer_1(self, inP, outP):  # 一分支，不用置换
        outP = inP
        constraint = [f"ASSERT({'{0}'.format(outP) + ' = {0}'.format(inP)});"]
        return constraint

    def p_layer_2(self, inP1, inP2, outP1, outP2):  # 二分支置换
        p_array = [inP1, inP2]
        out = super().DIF_Matrix_mul(p_array)
        constraint = [
            f"ASSERT({'{0}'.format(outP1) + '= {0}'.format(out[0])});",
            f"ASSERT({'{0}'.format(outP2) + '= {0}'.format(out[1])});",
        ]

        return constraint

    def p_layer_4(self, inP1, inP2, inP3, inP4, outP1, outP2, outP3, outP4):  # 四分支置换
        p_array = [inP1, inP2, inP3, inP4]
        out = super().DIF_Matrix_mul(p_array)
        constraint = [
            f"ASSERT({'{0}'.format(outP1) + '= {0}'.format(out[0])});",
            f"ASSERT({'{0}'.format(outP2) + '= {0}'.format(out[1])});",
            f"ASSERT({'{0}'.format(outP2) + '= {0}'.format(out[2])});",
            f"ASSERT({'{0}'.format(outP2) + '= {0}'.format(out[3])});",
        ]

        return constraint

    def S_box_Layer(self, inS, outS, inS1, outS1, S_Constraint):
        constraint = []
        if self.Sbox_bit != 8:
            # 先控制非零输入差分激活S盒
            for i in range(self.Sbox_bit):
                constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
                    f"ASSERT(BVGE(S["
                    f"{'0bin{0}@{1}@'.format('0' * (8 - self.Sbox_bit), inS) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), outS) + '], {0}[{1}:{1}]'.format(inS1, S_Constraint - i)}));"
                ]
            constraint += [f"ASSERT(BVGE(BVPLUS(4, "]
            for i in range(self.Sbox_bit):
                if i < self.Sbox_bit - 1:
                    constraint += [
                        f"{'0bin000@{0}'.format(inS1) + '[{0}:{0}],'.format(S_Constraint - i)}"
                    ]
                else:
                    constraint += [
                        f"{'0bin000@{0}'.format(inS1) + '[{0}:{0}]'.format(S_Constraint - i)}"
                    ]

            constraint += [
                f"), 0bin000@(S["
                f""
                f"{'0bin{0}@{1}@'.format('0' * (8 - self.Sbox_bit), inS) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), outS)}])));"
            ]

            # 再控制非零输出一定激活S盒
            for i in range(self.Sbox_bit):
                constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
                    f"ASSERT(BVGE(S["
                    f""
                    f"{'0bin{0}@{1}@'.format('0' * (8 - self.Sbox_bit), inS) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), outS) + '], {0}[{1}:{1}]'.format(outS1, S_Constraint - i)}));"
                ]
            constraint += [f"ASSERT(BVGE(BVPLUS(4, "]
            for i in range(self.Sbox_bit):
                if i < self.Sbox_bit - 1:
                    constraint += [
                        f"{'0bin000@{0}'.format(outS1) + '[{0}:{0}],'.format(S_Constraint - i)}"
                    ]
                else:
                    constraint += [
                        f"{'0bin000@{0}'.format(outS1) + '[{0}:{0}]'.format(S_Constraint - i)}"
                    ]

            constraint += [
                f"), 0bin000@(S["
                f""
                f"{'0bin{0}@{1}@'.format('0' * (8 - self.Sbox_bit), inS) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), outS)}])));"
            ]

        else:
            constraint = [
                f"ASSERT(NOT(S[{'{0}@'.format(inS) + '{0}'.format(outS)}] = 0bin0));"
            ]

        return constraint

    def OR_Layer(
        self, input1, input2, output1, input_1, input_2, output_1, S_Constraint
    ):
        constraint = []

        # 先控制非零输入差分激活S盒
        for i in range(self.Sbox_bit):
            constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
                f"ASSERT(BVGE(S["
                f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1) + ', {0}[{1}:{1}]'.format(input_1, S_Constraint - i)}));"
            ]
        constraint += [f"ASSERT(BVGE(BVPLUS(4, "]

        constraint += [
            f"{'0bin000@{0}'.format(input_1) + '[{0}:{0}],'.format(S_Constraint - i)}"
        ]
        constraint += [
            f"{'0bin000@{0}'.format(input_2) + '[{0}:{0}]'.format(S_Constraint - i)}"
        ]

        constraint += [
            f"), 0bin000@(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1)})));"
        ]

        # 再控制非零输出一定激活S盒
        constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
            f"ASSERT(BVGE(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1) + ', {0}[{1}:{1}]'.format(output_1, S_Constraint - i)}));"
        ]
        constraint += [f"ASSERT(BVGE(BVPLUS(4, "]
        constraint += [
            f"{'0bin000@{0}'.format(output_1) + '[{0}:{0}]'.format(S_Constraint - i)}"
        ]
        constraint += [
            f"), 0bin000@(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1)})));"
        ]
        constraint += ["\n"]

        return constraint

    # 非零输入必然导致S盒活跃，非零输出必然导致S盒活跃

    def AND_Layer(
        self, input1, input2, output1, input_1, input_2, output_1, S_Constraint
    ):
        constraint = []

        # 先控制非零输入差分激活S盒
        for i in range(self.Sbox_bit):
            constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
                f"ASSERT(BVGE(S["
                f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1) + ', {0}[{1}:{1}]'.format(input_1, S_Constraint - i)}));"
            ]
        constraint += [f"ASSERT(BVGE(BVPLUS(4, "]

        constraint += [
            f"{'0bin000@{0}'.format(input_1) + '[{0}:{0}],'.format(S_Constraint - i)}"
        ]
        constraint += [
            f"{'0bin000@{0}'.format(input_2) + '[{0}:{0}]'.format(S_Constraint - i)}"
        ]

        constraint += [
            f"), 0bin000@(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1)})));"
        ]

        # 再控制非零输出一定激活S盒
        constraint += [  # 问题：Sbox_bit不能超过8吗？懂了
            f"ASSERT(BVGE(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1) + ', {0}[{1}:{1}]'.format(output_1, S_Constraint - i)}));"
        ]
        constraint += [f"ASSERT(BVGE(BVPLUS(4, "]
        constraint += [
            f"{'0bin000@{0}'.format(output_1) + '[{0}:{0}]'.format(S_Constraint - i)}"
        ]
        constraint += [
            f"), 0bin000@(S["
            f"{'0bin{0}@{1}@{2}@'.format('0' * (8 - 2 * self.Sbox_bit), input1, input2) + '0bin{0}@{1}'.format('0' * (8 - self.Sbox_bit), output1)})));"
        ]
        constraint += ["\n"]

        return constraint

    # 这个函数需要参照DIF_Struct里面的函数修改一下
    def ZonggeshuConstraint(self, inS):  # 这里让sum1也加上去
        constraint = []
        j = self.Blocksize // self.Branch_number // self.Sbox_bit
        for num in range(j):
            if self.Sbox_bit != 8:
                self.sum1.append(
                    "|".join(
                        [
                            "{0}".format(inS) + "[{0}:{0}]".format(i)
                            for i in range(
                                num * self.Sbox_bit, (num + 1) * self.Sbox_bit
                            )
                        ]
                    )
                )
            else:
                self.sum1.append(
                    "|".join(
                        ["{0}[{1}:{1}]".format(inS, i) for i in range(self.Sbox_bit)]
                    )
                )

    def ZonggeshuConstraint_OR(self, input1, input2):  # 问题出在Sbox_bit上面
        self.sum1.append("{0}[{1}:{1}]|{2}[{1}:{1}]".format(input1, 0, input2))
        self.sum1.append("{0}[{1}:{1}]|{2}[{1}:{1}]".format(input1, 1, input2))

    def ZonggeshuConstraint_AND(self, input1, input2):  # 问题出在Sbox_bit上面
        self.sum1.append("{0}[{1}:{1}]|{2}[{1}:{1}]".format(input1, 0, input2))
        self.sum1.append("{0}[{1}:{1}]|{2}[{1}:{1}]".format(input1, 1, input2))

    def Function_Sbox(self, InF, OutF):
        constraint = []
        i = self.Blocksize // self.Branch_number // self.Sbox_bit
        for num in range(i):
            constraint += self.S_box_Layer(
                InF
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                OutF
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                InF,
                OutF,
                self.HalfofBlocksize - 1 - num * self.Sbox_bit,
            )

        return constraint

    def Function_OR(self, input1, input2, output):
        constraint = []
        i = self.Blocksize // self.Branch_number // self.Sbox_bit
        for num in range(i):
            constraint += self.OR_Layer(
                input1
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                input2
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                output
                + "[{0}:{1}]]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                input1,
                input2,
                output,
                self.HalfofBlocksize - 1 - num * self.Sbox_bit,
            )

        return constraint

    def Function_AND(self, input1, input2, output):
        constraint = []
        i = self.Blocksize // self.Branch_number // self.Sbox_bit
        for num in range(i):
            constraint += self.AND_Layer(
                input1
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                input2
                + "[{0}:{1}]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                output
                + "[{0}:{1}]]".format(
                    self.HalfofBlocksize - 1 - num * self.Sbox_bit,
                    self.HalfofBlocksize - self.Sbox_bit - num * self.Sbox_bit,
                ),
                input1,
                input2,
                output,
                self.HalfofBlocksize - 1 - num * self.Sbox_bit,
            )

        return constraint
    
    #     # 接收前端 JSON 并存储
    # def set_topology(self, json_data):
    #     self.topology_json = json_data
    #     # 初始化解析器
    #     self.parser = RoundGraphParser(json_data, self)

    def genEncryptSubjection(self, totalRound):
        constraint = []
        self.dynamic_vars = [] # 重置
        all_round_weights = [] # 存每一轮的 p 变量
        self.all_round_status = []

        for r in range(1, totalRound + 1):
            # 1. 生成每一轮内部的约束
            r_constraints, r_decls, r_weights, r_status = self.parser.gen_constraints(r)
            constraint.extend(r_constraints)
            self.dynamic_vars.extend(r_decls)
            all_round_weights.extend(r_weights)
            self.all_round_status.append(r_status)
            
            # 只有当不是最后一轮时才连接
            if r < totalRound:
                # 假设 JSON 里有 4 个分支，分别对应 input1~4 和 output1~4
                # 这里默认采用 Feistel/SPN 的直连逻辑：下一轮输入 = 当前轮输出
                # 如果是 Feistel 交换 (左=右, 右=左+F)，通常 JSON 里最后一层的连线决定了 output 的顺序
                # 所以这里简单的直连通常是正确的，只要前端把 output 端口定义好
                for b in range(1, self.Branch_number + 1):
                    # assert input{b}_r{r+1} = output{b}_r{r}
                    next_in = getattr(self, f"input{b}_At_Round")(r + 1)
                    curr_out = getattr(self, f"output{b}_At_Round")(r)
                    constraint.append(f"ASSERT({next_in} = {curr_out});")

        # 起点：输入差分不能全为0
        width = self.Blocksize // self.Branch_number
        zero_string = "0bin" + "0" * width
        
        # 2. 收集第一轮的所有输入变量名 (input1_r1, input2_r1...)
        r1_input_vars = []
        for b in range(1, self.Branch_number + 1):
            var_name = getattr(self, f"input{b}_At_Round")(1)
            r1_input_vars.append(var_name)
        
        # 3. 生成约束：ASSERT( NOT( (in1=0) AND (in2=0) AND ... ) );
        # 意思是：不能所有分支同时为 0
        
        # 构造 "inX = 0" 的条件列表
        zero_conditions = [f"({var} = {zero_string})" for var in r1_input_vars]
        
        # 用 " AND " 连接起来
        all_zeros = " AND ".join(zero_conditions)
        
        # 加上 NOT 和 ASSERT
        constraint.append(f"ASSERT(NOT({all_zeros}));")

        if all_round_weights:
            constraint.append("total_weight : BITVECTOR(16);")
            sum_str = "ASSERT(total_weight = BVPLUS(16"
            for p in all_round_weights:
                sum_str += f", {p}"
            sum_str += "));"
            constraint.append(sum_str)
            # 限制最大权重
            limit_bin = format(self.search_limit, '016b') 
            constraint.append(f"ASSERT(BVLE(total_weight, 0bin{limit_bin}));")
            
        return constraint

    def getVars(self, r):
        # 1. 收集所有动态生成的中间变量和系统输入/输出变量声明
        if not hasattr(self, 'dynamic_vars'):
            return ["zonggeshu : BITVECTOR(8);"] # 如果没有调用 genEncryptSubjection，只声明 zonggeshu

        # dynamic_vars 包含了所有声明，包括中间变量和系统变量（X_r1, Y_r1等）
        unique_dynamic_vars = list(set(self.dynamic_vars))
        
        # 2. 确保 zonggeshu 被声明
        unique_dynamic_vars.append("zonggeshu : BITVECTOR(8);")

        # 3. 移除任何重复的声明 (虽然 set() 已经去重，但为了代码清晰再检查一次)
        final_vars = list(set(unique_dynamic_vars))

        return final_vars

    def analyze_and_solve(self, S_num, cvc_file_path, extra_constraints=None):
        if not hasattr(self, 'search_limit'):
            self.search_limit = 128
        # 1. 生成约束
        DIFresult1 = self.genEncryptSubjection(self.Round)
        DIFresult2 = self.getVars(self.Round)
        
        # 2. 定义文件路径
        DIFlp_file = cvc_file_path

        # 3. 写入文件 (简化自您提供的 DIFanalyze 逻辑)
        with open(cvc_file_path, "w") as OFile:
            # 写入变量定义
            for i in DIFresult2: OFile.write(i + "\n")
            # 写入基础拓扑逻辑
            for i in DIFresult1: OFile.write(i + "\n")
            
            # 🌟 关键：插入阻断思想的约束
            if extra_constraints:
                OFile.write("\n% --- 路径阻断约束 ---\n")
                for con in extra_constraints:
                    OFile.write(f"{con.strip() if con.strip().endswith(';') else con.strip() + ';'}\n")

            # 写入求解指令
            OFile.write("QUERY(FALSE); \n") 
            OFile.write("COUNTEREXAMPLE; \n")
            # ... 写入所有其他断言 ...

        # 4. 调用求解器
        STP_COMMAND = ["stp", DIFlp_file]
        
        try:
            # check=True 会在返回非零状态码时抛出异常
            result = subprocess.run(STP_COMMAND, capture_output=True, text=True, check=False) # 建议改为 check=False 以捕获 STP 内部错误
            output = result.stdout

            if "Invalid." in output:
                print("✅ 求解成功: 找到差分路径。")
            elif "Valid." in output:
                print("❌ 求解失败: 未找到差分路径。")
            
            # 如果 STP 进程本身运行失败（例如找不到 stp 命令），则 result.returncode != 0
            if result.returncode != 0 and not output:
                 raise RuntimeError(f"STP returned error code {result.returncode}. Stderr: {result.stderr}")

            return output
        except Exception as e:
            # 重新抛出异常，让 Worker 的 try...except 捕获
            raise e
