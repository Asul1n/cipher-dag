from cipher_dag.utils.stp_expr import sbox_index_key

def build_sbox_activation(backend, sbox_key: str, signal_var: str, 
                          sbox_bit: int, s_constraint: int):
    """
    Sbox 激活约束的公共框架。
    差分和线性的 Sbox 算子都会调用这个。
    """
    for i in range(sbox_bit):
        backend.constraints.append(
            f"ASSERT(BVGE(S[{sbox_key}], {signal_var}[{s_constraint - i}:{s_constraint - i}]));"
        )
    
    sum_terms = [f"0bin000@{signal_var}[{s_constraint - i}:{s_constraint - i}]" 
                 for i in range(sbox_bit)]
    backend.constraints.append(
        f"ASSERT(BVGE(BVPLUS(4, {', '.join(sum_terms)}), 0bin000@(S[{sbox_key}])));"
    )