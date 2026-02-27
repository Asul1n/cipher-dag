import type { WorkflowNode } from "@/types/node-props";

/**
 * 注册表项类型：
 * 直接继承 WorkflowNode 并剔除实例相关的动态字段（id, position）
 */
export type NodeRegistryItem = Omit<WorkflowNode, 'id' | 'position'> & {
    vueRender: any;
    category: 'input' | 'key' | 'linear' | 'nonlinear' | 'constant';
    desc?: string;
}

export const nodeRegistry: NodeRegistryItem[] = [
    {
        type: 'plain-var',
        vueRender: 'PlainVarNode',
        category: 'input',
        data: {
            label: '变量输入',
            type: 'plain-var', // 对应数据载体内的类型
            icon: '/icons/input.svg',
            props: { 
                name: 'X1', 
                bitwidth: 8, 
                mode: 'input' 
            },
            ports: {
                inputs: [],
                outputs: ['X1']
            }
        }
    },
    {
        type: 'key-var',
        vueRender: 'KeyVarNode',
        category: 'key',
        data: {
            label: '密钥输入',
            type: 'plain-var',
            icon: '/icons/keyword.svg',
            props: {
                name: 'K1',
                bitwidth: 8,
            },
            ports: {
                inputs: [],
                outputs: ['K1']
            }
        }
    },
    {
        type: 'xor',
        vueRender: 'XorNode',
        category: 'linear',
        data: {
            label: '异或模块',
            type: 'xor',
            icon: '/icons/xor.svg',
            props: {
                name: 'xor_1',
                bitwidth: 8
            },
            ports: {
                inputs: ['in'],
                outputs: ['out']
            }
        }
    },
    {
        type: 'rotate',
        vueRender: 'RotateNode',
        category: 'linear',
        data: {
            label: '旋转模块',
            type: 'rotate',
            icon: '/icons/rotate.svg',
            props: { 
                name: 'rot_1', 
                direction: 'left', 
                offset: 1, 
                bitwidth: 8 
            },
            ports: {
                inputs: ['in'],
                outputs: ['out']
            }
        }
    },
    {
        type: 'modadd',
        vueRender: 'ModAddNode',
        category: 'nonlinear',
        data: {
            label: '模加模块',
            type: 'modadd',
            icon: '/icons/mod_plus.svg',
            props: {
                name: 'modadd_1',
                bitwidth: 8,
            },
            ports: {
                inputs: ['in'],
                outputs: ['out']
            }
        },

    },
    {
        type: 'constant',
        vueRender: 'ConstantNode',
        category: 'nonlinear',
        data: {
            label: '常量',
            type: 'constant',
            icon: '/icons/constant.svg',
            props: { 
                value: '0x0F', 
                bitwidth: 8 
            },
            ports: {
                inputs: [],
                outputs: ['out']
            }
        }
    }
];