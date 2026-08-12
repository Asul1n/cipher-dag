"""DLCT 演示预设数据。

内置修正后的正确算法数据，供学习演示开箱即用：
    - PRESENT S盒（4-bit，16 项）
    - SMS4 轮函数（4×8-bit S盒 + L 线性变换）
    - SPECK32 轮函数（ARX）
"""

from typing import Dict, List

# PRESENT S盒（标准公开参数）
PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]

# PRESENT pLayer（64-bit 比特置换）：bit i 移到位置 P(i) = 16·i mod 63（i≠63），P(63)=63
PRESENT_PLAYER = [
    16 * i % 63 if i != 63 else 63
    for i in range(64)
]

# SMS4 S盒（标准公开参数，256 项）
SMS4_SBOX = [
    0xd6, 0x90, 0xe9, 0xfe, 0xcc, 0xe1, 0x3d, 0xb7, 0x16, 0xb6, 0x14, 0xc2, 0x28, 0xfb, 0x2c, 0x05,
    0x2b, 0x67, 0x9a, 0x76, 0x2a, 0xbe, 0x04, 0xc3, 0xaa, 0x44, 0x13, 0x26, 0x49, 0x86, 0x06, 0x99,
    0x9c, 0x42, 0x50, 0xf4, 0x91, 0xef, 0x98, 0x7a, 0x33, 0x54, 0x0b, 0x43, 0xed, 0xcf, 0xac, 0x62,
    0xe4, 0xb3, 0x1c, 0xa9, 0xc9, 0x08, 0xe8, 0x95, 0x80, 0xdf, 0x94, 0xfa, 0x75, 0x8f, 0x3f, 0xa6,
    0x47, 0x07, 0xa7, 0xfc, 0xf3, 0x73, 0x17, 0xba, 0x83, 0x59, 0x3c, 0x19, 0xe6, 0x85, 0x4f, 0xa8,
    0x68, 0x6b, 0x81, 0xb2, 0x71, 0x64, 0xda, 0x8b, 0xf8, 0xeb, 0x0f, 0x4b, 0x70, 0x56, 0x9d, 0x35,
    0x1e, 0x24, 0x0e, 0x5e, 0x63, 0x58, 0xd1, 0xa2, 0x25, 0x22, 0x7c, 0x3b, 0x01, 0x21, 0x78, 0x87,
    0xd4, 0x00, 0x46, 0x57, 0x9f, 0xd3, 0x27, 0x52, 0x4c, 0x36, 0x02, 0xe7, 0xa0, 0xc4, 0xc8, 0x9e,
    0xea, 0xbf, 0x8a, 0xd2, 0x40, 0xc7, 0x38, 0xb5, 0xa3, 0xf7, 0xf2, 0xce, 0xf9, 0x61, 0x15, 0xa1,
    0xe0, 0xae, 0x5d, 0xa4, 0x9b, 0x34, 0x1a, 0x55, 0xad, 0x93, 0x32, 0x30, 0xf5, 0x8c, 0xb1, 0xe3,
    0x1d, 0xf6, 0xe2, 0x2e, 0x82, 0x66, 0xca, 0x60, 0xc0, 0x29, 0x23, 0xab, 0x0d, 0x53, 0x4e, 0x6f,
    0xd5, 0xdb, 0x37, 0x45, 0xde, 0xfd, 0x8e, 0x2f, 0x03, 0xff, 0x6a, 0x72, 0x6d, 0x6c, 0x5b, 0x51,
    0x8d, 0x1b, 0xaf, 0x92, 0xbb, 0xdd, 0xbc, 0x7f, 0x11, 0xd9, 0x5c, 0x41, 0x1f, 0x10, 0x5a, 0xd8,
    0x0a, 0xc1, 0x31, 0x88, 0xa5, 0xcd, 0x7b, 0xbd, 0x2d, 0x74, 0xd0, 0x12, 0xb8, 0xe5, 0xb4, 0xb0,
    0x89, 0x69, 0x97, 0x4a, 0x0c, 0x96, 0x77, 0x7e, 0x65, 0xb9, 0xf1, 0x09, 0xc5, 0x6e, 0xc6, 0x84,
    0x18, 0xf0, 0x7d, 0xec, 0x3a, 0xdc, 0x4d, 0x20, 0x79, 0xee, 0x5f, 0x3e, 0xd7, 0xcb, 0x39, 0x48,
]

# ChaCha quarter round 的 12 个操作（标准参数，32-bit）
CHA_CHA_QR_OPS = [
    {'op': 'modadd', 'inputs': ['a', 'b'], 'output': '_a1'},
    {'op': 'xor', 'inputs': ['d', '_a1'], 'output': '_d1'},
    {'op': 'rotate', 'input': '_d1', 'output': '_d2', 'shift': 16, 'direction': 'left'},
    {'op': 'modadd', 'inputs': ['c', '_d2'], 'output': '_c1'},
    {'op': 'xor', 'inputs': ['b', '_c1'], 'output': '_b1'},
    {'op': 'rotate', 'input': '_b1', 'output': '_b2', 'shift': 12, 'direction': 'left'},
    {'op': 'modadd', 'inputs': ['_a1', '_b2'], 'output': '_a2'},
    {'op': 'xor', 'inputs': ['_d2', '_a2'], 'output': '_d3'},
    {'op': 'rotate', 'input': '_d3', 'output': '_d4', 'shift': 8, 'direction': 'left'},
    {'op': 'modadd', 'inputs': ['_c1', '_d4'], 'output': '_c2'},
    {'op': 'xor', 'inputs': ['_b2', '_c2'], 'output': '_b3'},
    {'op': 'rotate', 'input': '_b3', 'output': '_b4', 'shift': 7, 'direction': 'left'},
]

# ChaCha Quarter Round（扁平版，4 分支，128-bit）
CHA_CHA_QR_FLAT = {
    'bitwidth': 32,
    'inputs': ['a', 'b', 'c', 'd'],
    'outputs': ['a', 'b', 'c', 'd'],
    'ops': CHA_CHA_QR_OPS + [
        {'op': 'copy', 'input': '_a2', 'output': 'a'},
        {'op': 'copy', 'input': '_b4', 'output': 'b'},
        {'op': 'copy', 'input': '_c2', 'output': 'c'},
        {'op': 'copy', 'input': '_d4', 'output': 'd'},
    ],
}

# ChaCha 完整一轮（宏版）：1 个 QR 宏 + 8 次应用（4 列 + 4 对角）
CHA_CHA_ROUND_MACRO = {
    'bitwidth': 32,
    'inputs': [f'x{i}' for i in range(16)],
    'outputs': [f'x{i}' for i in range(16)],
    'macros': {
        'qr': {
            'params': ['a', 'b', 'c', 'd'],
            'ops': CHA_CHA_QR_OPS,
            'results': {'a': '_a2', 'b': '_b4', 'c': '_c2', 'd': '_d4'},
        },
    },
    'applications': [
        # 列轮
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x4', 'c': 'x8', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x5', 'c': 'x9', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x6', 'c': 'x10', 'd': 'x14'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x7', 'c': 'x11', 'd': 'x15'}},
        # 对角轮
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x5', 'c': 'x10', 'd': 'x15'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x6', 'c': 'x11', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x7', 'c': 'x8', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x4', 'c': 'x9', 'd': 'x14'}},
    ],
}

# SPECK32 轮函数（标准参数：α=7, β=2，32-bit 模加）
SPECK32_ARX = {
    'bitwidth': 32,
    'inputs': ['x', 'y'],
    'outputs': ['x_p', 'y_p'],
    'ops': [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ],
}

DLCT_PRESETS: Dict[str, Dict] = {
    'present_sbox': {
        'name': 'PRESENT S盒',
        'structure': 'sbox',
        'description': '4-bit PRESENT S盒，单 S盒 DLCT（Walsh 变换，完整表）',
        'structuredConfig': {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        },
        'basicParams': {
            'algorithmName': 'PRESENT S-box',
            'roundNum': 1,
            'blockSize': 4,
            'branchNum': 1,
        },
    },
    'present_round': {
        'name': 'PRESENT 轮函数',
        'structure': 'spn',
        'description': 'PRESENT 轮函数：addRoundKey → 16×4bit S盒层 → pLayer 置换。'
                       '（密钥加在 DLCT 中抵消，分析 sBoxLayer + pLayer）',
        'structuredConfig': {
            'structure': 'spn',
            'sboxes': [
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
                {'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX},
            ],
            'linearLayer': {
                'type': 'permutation',
                'permTable': PRESENT_PLAYER,
                'bitwidth': 64,
            },
        },
        'basicParams': {
            'algorithmName': 'PRESENT round',
            'roundNum': 1,
            'blockSize': 64,
            'branchNum': 16,
        },
    },
    'sms4_round': {
        'name': 'SMS4 轮函数',
        'structure': 'spn',
        'description': 'SMS4 轮函数 T=L∘τ：4×8bit S盒 + 32bit 线性变换 L(B)=B⊕B<<<2⊕B<<<10⊕B<<<18⊕B<<<24',
        'structuredConfig': {
            'structure': 'spn',
            'sboxes': [
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
            ],
            'linearLayer': {
                'type': 'xor_rotations',
                'rotations': [0, 2, 10, 18, 24],
                'bitwidth': 32,
            },
        },
        'basicParams': {
            'algorithmName': 'SMS4 round',
            'roundNum': 1,
            'blockSize': 32,
            'branchNum': 4,
        },
    },
    'speck_round': {
        'name': 'SPECK32 轮函数',
        'structure': 'arx',
        'description': 'SPECK32 轮函数（ARX）：x\'=ROR(x,7)⊞y; y\'=ROL(y,2)⊕x\'',
        'structuredConfig': {
            'structure': 'arx',
            'arx': SPECK32_ARX,
        },
        'basicParams': {
            'algorithmName': 'SPECK32 round',
            'roundNum': 1,
            'blockSize': 64,
            'branchNum': 2,
        },
    },
    'chacha_qr': {
        'name': 'ChaCha Quarter Round',
        'structure': 'arx',
        'description': 'ChaCha 四分之一轮（4×32-bit）：a+=b; d^=a; d<<<16; c+=d; b^=c; b<<<12; a+=b; d^=a; d<<<8; c+=d; b^=c; b<<<7',
        'structuredConfig': {
            'structure': 'arx',
            'arx': CHA_CHA_QR_FLAT,
        },
        'basicParams': {
            'algorithmName': 'ChaCha QR',
            'roundNum': 1,
            'blockSize': 128,
            'branchNum': 4,
        },
    },
    'chacha_round': {
        'name': 'ChaCha 轮函数（宏展开）',
        'structure': 'arx',
        'description': 'ChaCha 完整一轮：1 个 QR 宏 + 8 次应用（4 列 + 4 对角，16×32-bit）。'
                       '演示宏展开：QR 定义一次，通过 applications 绑定到矩阵列/对角线',
        'structuredConfig': {
            'structure': 'arx',
            'arx': CHA_CHA_ROUND_MACRO,
        },
        'basicParams': {
            'algorithmName': 'ChaCha round',
            'roundNum': 1,
            'blockSize': 512,
            'branchNum': 16,
        },
    },
}


def list_presets() -> List[str]:
    """返回预设 ID 列表。"""
    return list(DLCT_PRESETS.keys())


def get_preset(preset_id: str) -> Dict:
    """按 ID 获取预设。"""
    if preset_id not in DLCT_PRESETS:
        raise KeyError(f"Unknown DLCT preset: {preset_id}")
    return DLCT_PRESETS[preset_id]
