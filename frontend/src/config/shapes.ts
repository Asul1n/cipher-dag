import { Node } from '@antv/x6'
import { register } from '@antv/x6-vue-shape'
import { nodeRegistry } from './nodeRegistry'
import { nodeComponentMap } from './nodeComponentMap'

export const registerAllShapes = () => {
  nodeRegistry.forEach(item => {
    // 使用 registry 中定义的标准 shape 名称
    const shapeName = item.shape
    
    if (Node.registry.exist(shapeName)) return

    // 默认宽高
    let width = 32
    let height = 32

    // 1. 准备基础样式 (bodyAttrs)
    const bodyAttrs: any = {
      fill: '#ffffff',
      stroke: '#1e293b',
      strokeWidth: 1.2,
      rx: 4,
    }

    // 2. 根据类型定制外观样式
    if (item.type === 'xor') {
      bodyAttrs.rx = 16 // 圆形外框
    } 
    else if (item.type === 'modadd') {
      bodyAttrs.rx = 2 // 模加方框
    }
    else if (item.type === 'rotate') {
      width = 32
      height = 24
      bodyAttrs.rx = 2
    }
    else if (item.type === 'key-var') {
      width = 40
      height = 26
      bodyAttrs.rx = 2
      bodyAttrs.fill = '#f8fafc'
      bodyAttrs.strokeWidth = 1
    }
    else if (item.type === 'plain-var') {
      width = 60
      height = 26
      bodyAttrs.strokeDasharray = '4,4'
      bodyAttrs.rx = 2
    }
    else if (item.type === 'constant') {
      width = 46
      height = 22
      bodyAttrs.fill = '#f1f5f9'
      bodyAttrs.stroke = '#cbd5e1'
      bodyAttrs.rx = 2
    }

    // 3. 构建端口逻辑 (基于新版 nodeRegistry 的 ports 属性)
    const portItems: any[] = []

    // 处理输入端口 (In-Ports)
    item.ports.inputs.forEach(id => {
      const port: any = { id, group: 'in' }
      // 特殊处理：如果是左右对称布局的输入点
      if (id === 'in-l') port.args = { x: '30%' }
      if (id === 'in-r') port.args = { x: '70%' }
      portItems.push(port)
    })

    // 处理输出端口 (Out-Ports)
    item.ports.outputs.forEach(id => {
      portItems.push({ id, group: 'out' })
    })

    // 4. 执行 X6 注册
    register({
      shape: shapeName,
      width,
      height,
      component: nodeComponentMap[item.type],
      attrs: {
        body: bodyAttrs
      },
      ports: {
        groups: {
          in: { 
            position: 'top', 
            attrs: { 
              circle: { r: 3, magnet: true, fill: '#fff', stroke: '#2563eb', strokeWidth: 1 } 
            } 
          },
          out: { 
            position: 'bottom', 
            attrs: { 
              circle: { r: 3, magnet: true, fill: '#fff', stroke: '#2563eb', strokeWidth: 1 } 
            } 
          }
        },
        items: portItems
      }
    })
  })
}