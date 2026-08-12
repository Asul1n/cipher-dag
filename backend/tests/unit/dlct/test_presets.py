"""Unit tests for DLCT demo presets."""

from backend.app.services.dlct.presets import DLCT_PRESETS, get_preset, list_presets


class TestDLCTPresets:
    def test_list_presets_has_three(self):
        names = list_presets()
        assert 'present_sbox' in names
        assert 'sms4_round' in names
        assert 'speck_round' in names

    def test_present_sbox_data(self):
        preset = get_preset('present_sbox')
        assert preset['structure'] == 'sbox'
        table = preset['structuredConfig']['sboxes'][0]['table']
        assert len(table) == 16
        # PRESENT S盒标准值校验
        assert table == [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                         0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]

    def test_sms4_round_data(self):
        preset = get_preset('sms4_round')
        assert preset['structure'] == 'spn'
        sboxes = preset['structuredConfig']['sboxes']
        assert len(sboxes) == 4
        for sb in sboxes:
            assert sb['inputSize'] == 8
            assert len(sb['table']) == 256
        rotations = preset['structuredConfig']['linearLayer']['rotations']
        assert rotations == [0, 2, 10, 18, 24]

    def test_speck_round_data(self):
        preset = get_preset('speck_round')
        assert preset['structure'] == 'arx'
        arx = preset['structuredConfig']['arx']
        assert arx['bitwidth'] == 32
        assert arx['inputs'] == ['x', 'y']
        assert arx['outputs'] == ['x_p', 'y_p']
        assert len(arx['ops']) >= 3

    def test_unknown_preset_raises(self):
        try:
            get_preset('not_exist')
            assert False, "should raise KeyError"
        except KeyError:
            pass


class TestPresentRoundPreset:
    def test_present_round_structure(self):
        preset = get_preset('present_round')
        assert preset['structure'] == 'spn'
        sboxes = preset['structuredConfig']['sboxes']
        assert len(sboxes) == 16
        for sb in sboxes:
            assert sb['inputSize'] == 4
            assert len(sb['table']) == 16
        ll = preset['structuredConfig']['linearLayer']
        assert ll['type'] == 'permutation'
        assert len(ll['permTable']) == 64
        assert ll['bitwidth'] == 64

    def test_present_player_correctness(self):
        """PRESENT pLayer：P(i)=16i mod 63（i≠63），P(63)=63。"""
        preset = get_preset('present_round')
        perm = preset['structuredConfig']['linearLayer']['permTable']
        for i in range(63):
            assert perm[i] == (16 * i) % 63
        assert perm[63] == 63
        # 置换应是一一映射（0..63 各出现一次）
        assert sorted(perm) == list(range(64))


class TestChaChaPresets:
    def test_list_includes_chacha(self):
        names = list_presets()
        assert 'chacha_qr' in names
        assert 'chacha_round' in names

    def test_chacha_qr_flat(self):
        preset = get_preset('chacha_qr')
        assert preset['structure'] == 'arx'
        arx = preset['structuredConfig']['arx']
        assert arx['inputs'] == ['a', 'b', 'c', 'd']
        assert arx['bitwidth'] == 32
        # 12 操作 + 4 copy 回写
        assert len(arx['ops']) == 16

    def test_chacha_round_uses_macros(self):
        preset = get_preset('chacha_round')
        assert preset['structure'] == 'arx'
        arx = preset['structuredConfig']['arx']
        assert 'qr' in arx['macros']
        assert len(arx['applications']) == 8
        assert len(arx['inputs']) == 16
        assert len(arx['outputs']) == 16

    def test_chacha_round_expands_correctly(self):
        """完整 ChaCha 一轮经归一化应展开为 8×(12+4)=128 个扁平 ops。"""
        from backend.app.services.dlct.input_normalizer import normalize_structured_config
        preset = get_preset('chacha_round')
        result = normalize_structured_config(
            preset['structuredConfig'], preset['basicParams']
        )
        assert result.structure == 'arx'
        assert len(result.arx['ops']) == 128
        assert 'macros' not in result.arx
