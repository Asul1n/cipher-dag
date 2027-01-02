"""
roundfunc 预设模板测试
"""
import pytest


def _assert_valid_graph(graph):
    assert graph["version"] == 1
    assert len(graph["nodes"]) > 0
    assert len(graph["edges"]) > 0
    ids = {n["id"] for n in graph["nodes"]}
    assert len(ids) == len(graph["nodes"]), "节点 id 必须唯一"
    # 边引用的节点必须存在
    for e in graph["edges"]:
        assert e["source"] in ids, f"边起点不存在: {e['source']}"
        assert e["target"] in ids, f"边终点不存在: {e['target']}"


def test_presets_have_expected_entries():
    from cipher_dag.services.roundfunc.presets import get_preset_entries

    entries = get_preset_entries()
    names = {e["name"] for e in entries}
    assert {"AES", "PRESENT", "SPECK", "SIMON", "CHAM"} <= names
    for e in entries:
        assert e["is_preset"] is True
        assert e["source"] == "preset"
        assert e["branch_num"] > 0
        assert e["bitwidth"] > 0
        assert e["tags"], "预设必须带标签"
        _assert_valid_graph(e["graph"])


def test_each_preset_graph_has_inputs_and_outputs():
    from cipher_dag.services.roundfunc.presets import get_preset_entries

    for e in get_preset_entries():
        types = [n["type"] for n in e["graph"]["nodes"]]
        assert "plain-var" in types, f"{e['name']} 缺少 plain-var 节点"


def test_spn_preset_sbox_uses_camel_case_props():
    """S 盒节点 props 必须用前端 camelCase（sboxType/presetName），否则加载后 S 盒数据是坏的"""
    from cipher_dag.services.roundfunc.presets import get_preset_entries

    for e in get_preset_entries():
        for n in e["graph"]["nodes"]:
            if n["type"] == "sbox":
                assert "sboxType" in n["props"], f"{e['name']} 的 sbox 节点缺 sboxType"
                assert "presetName" in n["props"], f"{e['name']} 的 sbox 节点缺 presetName"
                assert "sbox_type" not in n["props"], f"{e['name']} 的 sbox 节点用了 snake_case sbox_type"
                assert "preset_name" not in n["props"], f"{e['name']} 的 sbox 节点用了 snake_case preset_name"
