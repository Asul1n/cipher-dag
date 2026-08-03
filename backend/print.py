import os
from pathlib import Path
from lxml import etree  # 如果没有安装 lxml，也可以使用 xml.etree.ElementTree

def build_directory_tree(path, parent_element):
    """
    递归构建 XML 目录树
    """
    p = Path(path)
    # 忽略以 . 开头的隐藏文件夹（如 .git, .idea）和 __pycache__
    ignored = {'.git', '.idea', '__pycache__', '.venv', 'node_modules'}
    
    # 获取当前目录下所有条目并排序
    try:
        items = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name))
    except PermissionError:
        return

    for item in items:
        if item.name in ignored:
            continue
            
        # 根据是文件还是文件夹创建节点
        tag = "Directory" if item.is_dir() else "File"
        child = etree.SubElement(parent_element, tag, name=item.name)
        
        if item.is_dir():
            build_directory_tree(item, child)

def print_project_structure(root_path="."):
    # 创建根节点
    root_name = Path(root_path).resolve().name
    root = etree.Element("Project", name=root_name)
    
    # 构建树
    build_directory_tree(root_path, root)
    
    # 格式化打印
    xml_str = etree.tostring(root, pretty_print=True, encoding='unicode')
    print(xml_str)

if __name__ == "__main__":
    # 打印当前目录结构
    print_project_structure()