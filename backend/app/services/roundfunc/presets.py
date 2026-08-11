"""
内置轮函数预设模板

每个模板是一条完整的规范图数据（RoundFunctionGraph）+ 元数据 + 标签。
预设只读"数据"，可编辑/删除的是存储在库中的副本；模板本体仅在种子时被写入。
"""
from typing import Any, Dict, List


def _n(nid: str, name: str, type_: str, x: int, y: int, **props: Any) -> Dict[str, Any]:
    """构造节点字典"""
    return {"id": nid, "name": name, "type": type_, "x": x, "y": y, "props": props}


def _e(src: str, sp: str, tgt: str, tp: str) -> Dict[str, str]:
    """构造边字典"""
    return {"source": src, "sourcePort": sp, "target": tgt, "targetPort": tp}


def _entry(name: str, branch_num: int, bitwidth: int, tags: List[str],
           graph: Dict[str, Any]) -> Dict[str, Any]:
    """构造库条目（不含 id/时间戳，种子时由 LibraryStore 生成）"""
    return {
        "name": name,
        "branch_num": branch_num,
        "bitwidth": bitwidth,
        "tags": tags,
        "is_preset": True,
        "source": "preset",
        "graph": graph,
    }


def _speck_round(bitwidth: int = 32) -> Dict[str, Any]:
    """SPECK 风格 2 分支 ARX 轮：x=(x<<<8 + y)^k, y=(y<<<3)^x"""
    bw = bitwidth
    nodes = [
        _n("in_x", "X", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in_y", "Y", "plain-var", 60, 200, bitwidth=bw, mode="input"),
        _n("rot_x", "ROTL8", "rotate", 220, 40, bitwidth=bw, direction="left", offset=8),
        _n("rot_y", "ROTL3", "rotate", 220, 240, bitwidth=bw, direction="left", offset=3),
        _n("add", "ADD", "modadd", 380, 120, bitwidth=bw),
        _n("xor1", "XOR1", "xor", 540, 120, bitwidth=bw),
        _n("key", "K", "key-var", 400, 320, bitwidth=bw),
        _n("xor2", "XOR2", "xor", 540, 300, bitwidth=bw),
        _n("out_x", "X'", "plain-var", 700, 120, bitwidth=bw, mode="output"),
        _n("out_y", "Y'", "plain-var", 700, 300, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in_x", "out", "rot_x", "in"),
        _e("rot_x", "out", "add", "in-l"),
        _e("in_y", "out", "add", "in-r"),
        _e("add", "out", "xor1", "in-l"),
        _e("key", "out", "xor1", "in-r"),
        _e("in_y", "out", "rot_y", "in"),
        _e("rot_y", "out", "xor2", "in-r"),
        _e("xor1", "out", "xor2", "in-l"),
        _e("xor1", "out", "out_x", "in"),
        _e("xor2", "out", "out_y", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _simon_round(bitwidth: int = 32) -> Dict[str, Any]:
    """SIMON 风格 2 分支轮：x=(x<<<1 & x<<<8)^y^k, y=x^(y<<<3)"""
    bw = bitwidth
    nodes = [
        _n("in_x", "X", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in_y", "Y", "plain-var", 60, 220, bitwidth=bw, mode="input"),
        _n("rot1", "ROTL1", "rotate", 220, 40, bitwidth=bw, direction="left", offset=1),
        _n("rot8", "ROTL8", "rotate", 220, 120, bitwidth=bw, direction="left", offset=8),
        _n("and", "AND", "xor", 380, 80, bitwidth=bw),  # 用 xor 节点替代 AND 占位（平台暂无 AND 算子）
        _n("xor_a", "XORA", "xor", 380, 220, bitwidth=bw),
        _n("key", "K", "key-var", 400, 320, bitwidth=bw),
        _n("xor_b", "XORB", "xor", 540, 200, bitwidth=bw),
        _n("rot3", "ROTL3", "rotate", 540, 320, bitwidth=bw, direction="left", offset=3),
        _n("xor_c", "XORC", "xor", 700, 240, bitwidth=bw),
        _n("out_x", "X'", "plain-var", 860, 200, bitwidth=bw, mode="output"),
        _n("out_y", "Y'", "plain-var", 860, 320, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in_x", "out", "rot1", "in"),
        _e("in_x", "out", "rot8", "in"),
        _e("rot1", "out", "and", "in-l"),
        _e("rot8", "out", "and", "in-r"),
        _e("and", "out", "xor_a", "in-l"),
        _e("in_y", "out", "xor_a", "in-r"),
        _e("xor_a", "out", "xor_b", "in-l"),
        _e("key", "out", "xor_b", "in-r"),
        _e("in_y", "out", "rot3", "in"),
        _e("xor_b", "out", "xor_c", "in-l"),
        _e("rot3", "out", "xor_c", "in-r"),
        _e("xor_b", "out", "out_x", "in"),
        _e("xor_c", "out", "out_y", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _cham_round(bitwidth: int = 32) -> Dict[str, Any]:
    """CHAM 风格 4 分支 ARX 轮（简化：每分支一次 rotate + xor 密钥，无重复端口目标）"""
    bw = bitwidth
    nodes = [
        _n("in0", "W0", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in1", "W1", "plain-var", 60, 160, bitwidth=bw, mode="input"),
        _n("in2", "W2", "plain-var", 60, 280, bitwidth=bw, mode="input"),
        _n("in3", "W3", "plain-var", 60, 400, bitwidth=bw, mode="input"),
        _n("rot0", "ROTL", "rotate", 220, 40, bitwidth=bw, direction="left", offset=1),
        _n("rot1", "ROTL", "rotate", 220, 160, bitwidth=bw, direction="left", offset=1),
        _n("rot2", "ROTL", "rotate", 220, 280, bitwidth=bw, direction="left", offset=1),
        _n("rot3", "ROTL", "rotate", 220, 400, bitwidth=bw, direction="left", offset=1),
        _n("xor0", "XOR0", "xor", 400, 40, bitwidth=bw),
        _n("xor1", "XOR1", "xor", 400, 160, bitwidth=bw),
        _n("xor2", "XOR2", "xor", 400, 280, bitwidth=bw),
        _n("xor3", "XOR3", "xor", 400, 400, bitwidth=bw),
        _n("key0", "K0", "key-var", 400, 460, bitwidth=bw),
        _n("out0", "W0'", "plain-var", 560, 40, bitwidth=bw, mode="output"),
        _n("out1", "W1'", "plain-var", 560, 160, bitwidth=bw, mode="output"),
        _n("out2", "W2'", "plain-var", 560, 280, bitwidth=bw, mode="output"),
        _n("out3", "W3'", "plain-var", 560, 400, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in0", "out", "rot0", "in"),
        _e("rot0", "out", "xor0", "in-l"),
        _e("key0", "out", "xor0", "in-r"),
        _e("in1", "out", "rot1", "in"),
        _e("rot1", "out", "xor1", "in-l"),
        _e("key0", "out", "xor1", "in-r"),
        _e("in2", "out", "rot2", "in"),
        _e("rot2", "out", "xor2", "in-l"),
        _e("key0", "out", "xor2", "in-r"),
        _e("in3", "out", "rot3", "in"),
        _e("rot3", "out", "xor3", "in-l"),
        _e("key0", "out", "xor3", "in-r"),
        _e("xor0", "out", "out0", "in"),
        _e("xor1", "out", "out1", "in"),
        _e("xor2", "out", "out2", "in"),
        _e("xor3", "out", "out3", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _spn_round(name: str, bitwidth: int, sbox_preset: str, branches: int = 4) -> Dict[str, Any]:
    """通用 SPN 轮：branches 路 S盒 → 逐路异或密钥 → 输出"""
    bw = bitwidth
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    for i in range(branches):
        base_x = 80 + i * 180
        nodes.append(_n(f"in{i}", f"P{i}", "plain-var", base_x, 40, bitwidth=bw, mode="input"))
        nodes.append(_n(f"sbox{i}", f"S{i}", "sbox", base_x, 140,
                        bitwidth=bw, sbox_type="preset", preset_name=sbox_preset))
        nodes.append(_n(f"key{i}", f"K{i}", "key-var", base_x - 60, 260, bitwidth=bw))
        nodes.append(_n(f"xor{i}", f"X{i}", "xor", base_x, 280, bitwidth=bw))
        nodes.append(_n(f"out{i}", f"C{i}", "plain-var", base_x, 380, bitwidth=bw, mode="output"))
        edges.append(_e(f"in{i}", "out", f"sbox{i}", "in"))
        edges.append(_e(f"sbox{i}", "out", f"xor{i}", "in-l"))
        edges.append(_e(f"key{i}", "out", f"xor{i}", "in-r"))
        edges.append(_e(f"xor{i}", "out", f"out{i}", "in"))
    return {"version": 1, "nodes": nodes, "edges": edges}


def _aes_round() -> Dict[str, Any]:
    """AES 风格 SPN 轮（4 路 8bit，AES S盒）"""
    return _spn_round("AES", 8, "aes", 4)


def _present_round() -> Dict[str, Any]:
    """PRESENT 风格 SPN 轮（4 路 4bit，PRESENT S盒）"""
    return _spn_round("PRESENT", 4, "present", 4)


def get_preset_entries() -> List[Dict[str, Any]]:
    """返回内置预设条目的模板列表（种子用）"""
    return [
        _entry("AES", 4, 8, ["SPN", "AES", "4路", "8bit"], _aes_round()),
        _entry("PRESENT", 4, 4, ["SPN", "PRESENT", "4路", "4bit"], _present_round()),
        _entry("SPECK", 2, 32, ["ARX", "SPECK", "2路", "32bit"], _speck_round(32)),
        _entry("SIMON", 2, 32, ["ARX", "SIMON", "2路", "32bit"], _simon_round(32)),
        _entry("CHAM", 4, 32, ["ARX", "CHAM", "4路", "32bit"], _cham_round(32)),
    ]
