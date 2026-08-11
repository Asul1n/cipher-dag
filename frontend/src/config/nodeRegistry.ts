// nodeRegistry.ts
import type { NodeRegistryItem } from "@/types/node-props";

export const nodeRegistry: NodeRegistryItem[] = [
    {
        type: 'plain-var',
        shape: 'cipher-plain-var',
        label: '变量输入',
        category: 'input',
        icon: '/icons/input.svg',
        vueRender: "PlainVarNode",
        // 变量输入作为源头，通常只有输出端口
        ports: {
            inputs: [],
            outputs: ['out']
        },
        defaultData: { 
            name: 'X1', 
            bitwidth: 8, 
            mode: 'input' 
        }
    },
    {
        type: 'key-var',
        shape: 'cipher-key-var',
        label: '密钥输入',
        category: 'key',
        icon: '/icons/keyword.svg',
        vueRender: "KeyVarNode",
        ports: {
            inputs: [],
            outputs: ['out']
        },
        defaultData: {
            name: 'K1',
            bitwidth: 8
        }
    },
    {
        type: 'xor',
        shape: 'cipher-xor',
        label: '异或模块',
        category: 'linear',
        icon: '/icons/xor.svg',
        vueRender: "XorNode",
        // 异或需要两个输入，一个输出
        ports: {
            inputs: ['in-l', 'in-r'], 
            outputs: ['out']
        },
        defaultData: {
            name: 'xor_1',
            bitwidth: 8
        }
    },
    {
        type: 'rotate',
        shape: 'cipher-rotate',
        label: '旋转模块',
        category: 'linear',
        icon: '/icons/rotate.svg',
        vueRender: "RotateNode",
        ports: {
            inputs: ['in'],
            outputs: ['out']
        },
        defaultData: { 
            name: 'rot_1', 
            direction: 'left', 
            offset: 1, 
            bitwidth: 8 
        }
    },
    {
        type: 'modadd',
        shape: 'cipher-modadd',
        label: '模加模块',
        category: 'nonlinear',
        icon: '/icons/mod_plus.svg',
        vueRender: "ModAddNode",
        ports: {
            inputs: ['in-l', 'in-r'],
            outputs: ['out']
        },
        defaultData: {
            name: 'modadd_1',
            bitwidth: 8
        }
    },
    {
        type: 'constant',
        shape : 'cipher-constant',
        label: '常量',
        category: 'constant',
        icon: '/icons/constant.svg',
        vueRender: "ConstantNode",
        ports: {
            inputs: [],
            outputs: ['out']
        },
        defaultData: {
            value: '0x0F',
            bitwidth: 8
        }
    },
    {
        type: 'sbox',
        shape: 'cipher-sbox',
        label: 'S盒模块',
        category: 'nonlinear',
        icon: '/icons/sbox.svg',
        vueRender: "SBoxNode",
        ports: {
            inputs: ['in'],
            outputs: ['out']
        },
        defaultData: {
            name: 'sbox_1',
            bitwidth: 8,
            sboxType: 'preset',
            presetName: 'aes',
            customTable: [],
            validationStatus: null
        }
    }
];