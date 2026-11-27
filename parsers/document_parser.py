# 导入 dataclass 装饰器，用于定义结构化数据类
from dataclasses import dataclass
# 导入 csv 标准库，用于解析 CSV 文件
import csv
# 导入 io 标准库，用于在内存中处理字符串流
import io
# 导入 pathlib 的 Path，用于处理文件路径
from pathlib import Path

# 导入 python-docx 的 Document 类，用于解析 Word 文档
from docx import Document
# 导入 pymupdf（PyMuPDF 的新名称），用于解析 PDF 文档
import pymupdf as fitz
# 导入 openpyxl 的 load_workbook，用于解析 Excel 文档
from openpyxl import load_workbook

# 定义一个章节片段的数据类，保存标题路径和正文内容
@dataclass
class Section:
    # 标题路径，多个标题用 " > " 连接，例如 "第一章 > 1.1 概述"
    title_path: str
    # 该章节的正文内容
    content: str

# 根据文件扩展名分发到对应的解析器，返回章节片段列表
def parse_document(file_path, file_format):
    # 按文件格式选择对应的解析函数
    parsers = {
        # Word 文档解析器
        "docx": parse_docx,
        # PDF 文档解析器
        "pdf": parse_pdf,
        # 纯文本解析器
        "txt": parse_txt,
        # Markdown 解析器
        "md": parse_md,
        # Excel 解析器
        "xlsx": parse_xlsx,
        # CSV 解析器
        "csv": parse_csv,
    }
    # 取得对应格式的解析函数，找不到则抛出异常
    parser = parsers.get(file_format)
    # 若格式不支持，抛出异常
    if parser is None:
        # 抛出不支持格式异常
        raise ValueError(f"不支持的文件格式：{file_format}")
    # 调用解析器并返回章节片段列表
    return parser(Path(file_path))

# 判断一行文本是否为 Markdown 标题，返回标题层级（1-6），非标题返回 0
def detect_md_heading(line):
    # 去掉行首空白后统计井号个数
    stripped = line.lstrip()
    # 统计开头的井号数量
    level = len(stripped) - len(stripped.lstrip("#"))
    # 若井号在 1 到 6 之间且井号后有空格，认定为标题
    if 1 <= level <= 6 and len(stripped) > level and stripped[level] == " ":
        # 返回标题层级
        return level
    # 不是标题返回 0
    return 0

# 解析 Markdown 文档，按标题层级构建章节结构
def parse_md(path):
    # 读取文件内容，兼容 UTF-8 和 GBK 编码
    text = read_text_file(path)
    # 按行切分文本
    lines = text.splitlines()
    # 初始化章节列表
    sections = []
    # 初始化标题栈，元素为 (层级, 标题文本)
    heading_stack = []
    # 初始化当前章节的内容缓冲区
    buffer = []
    # 初始化当前章节的标题路径
    current_path = ""
    # 逐行遍历文本
    for line in lines:
        # 检测当前行是否为标题
        level = detect_md_heading(line)
        # 如果是标题行
        if level > 0:
            # 若缓冲区有内容，先保存上一个章节
            if buffer:
                # 添加上一个章节
                sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
                # 清空缓冲区
                buffer = []
            # 提取标题文本
            title = line.lstrip()[level:].strip()
            # 弹出层级大于等于当前的标题
            while heading_stack and heading_stack[-1][0] >= level:
                # 弹出栈顶标题
                heading_stack.pop()
            # 将当前标题入栈
            heading_stack.append((level, title))
            # 用栈中标题拼出标题路径
            current_path = " > ".join(item[1] for item in heading_stack)
        # 如果不是标题行
        else:
            # 将内容行加入缓冲区
            buffer.append(line)
    # 循环结束后保存最后一个章节
    if buffer:
        # 添加最后一个章节
        sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
    # 返回章节列表
    return sections

# 解析 Word 文档，按标题样式构建章节结构
def parse_docx(path):
    # 打开 Word 文档
    doc = Document(str(path))
    # 初始化章节列表
    sections = []
    # 初始化标题栈，元素为 (层级, 标题文本)
    heading_stack = []
    # 初始化当前章节的内容缓冲区
    buffer = []
    # 初始化当前章节的标题路径
    current_path = ""
    # 遍历文档中的所有段落
    for paragraph in doc.paragraphs:
        # 获取段落文本
        text = paragraph.text.strip()
        # 获取段落样式名
        style_name = paragraph.style.name if paragraph.style else ""
        # 判断是否为标题样式，支持中英文样式名
        level = parse_heading_style(style_name)
        # 如果是标题段落
        if level > 0 and text:
            # 若缓冲区有内容，先保存上一个章节
            if buffer:
                # 添加上一个章节
                sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
                # 清空缓冲区
                buffer = []
            # 弹出层级大于等于当前的标题
            while heading_stack and heading_stack[-1][0] >= level:
                # 弹出栈顶标题
                heading_stack.pop()
            # 将当前标题入栈
            heading_stack.append((level, text))
            # 用栈中标题拼出标题路径
            current_path = " > ".join(item[1] for item in heading_stack)
        # 如果不是标题段落且有正文
        elif text:
            # 将正文加入缓冲区
            buffer.append(text)
    # 循环结束后保存最后一个章节
    if buffer:
        # 添加最后一个章节
        sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
    # 返回章节列表
    return sections

# 解析段落样式名，返回标题层级，非标题返回 0
def parse_heading_style(style_name):
    # 将样式名转为小写统一处理
    name = style_name.lower()
    # 处理英文 Heading 1 到 Heading 9 样式
    if name.startswith("heading "):
        # 提取标题层级数字
        digit = name.replace("heading ", "").strip()
        # 若是数字则返回对应层级
        if digit.isdigit():
            # 返回标题层级
            return int(digit)
    # 处理中文"标题 1"到"标题 9"样式
    if name.startswith("标题 "):
        # 提取标题层级数字
        digit = name.replace("标题 ", "").strip()
        # 若是数字则返回对应层级
        if digit.isdigit():
            # 返回标题层级
            return int(digit)
    # 处理 Title 样式，视为一级标题
    if name == "title":
        # 返回一级标题
        return 1
    # 非标题样式返回 0
    return 0

# 解析 PDF 文档，按页提取文本并尝试用字号识别标题
def parse_pdf(path):
    # 打开 PDF 文档
    doc = fitz.open(str(path))
    # 初始化所有页面的文本行
    all_lines = []
    # 遍历每一页
    for page in doc:
        # 以字典模式提取页面文本块
        blocks = page.get_text("dict")["blocks"]
        # 遍历每个文本块
        for block in blocks:
            # 只处理文本类型块
            if block.get("type") != 0:
                # 跳过非文本块
                continue
            # 遍历块中的每一行
            for line in block.get("lines", []):
                # 收集该行的所有文本片段
                spans = line.get("spans", [])
                # 拼接该行文本
                text = "".join(span["text"] for span in spans).strip()
                # 若该行为空则跳过
                if not text:
                    # 跳过空行
                    continue
                # 取得该行的最大字号
                font_size = max((span["size"] for span in spans), default=0)
                # 将 (文本, 字号) 加入列表
                all_lines.append((text, font_size))
    # 关闭 PDF 文档
    doc.close()
    # 若没有提取到文本，返回空列表
    if not all_lines:
        # 返回空章节列表
        return []
    # 计算正文字号，取所有字号的中位数
    sizes = sorted(size for _, size in all_lines)
    # 取得中位数作为正文字号
    body_size = sizes[len(sizes) // 2]
    # 初始化章节列表
    sections = []
    # 初始化标题栈
    heading_stack = []
    # 初始化内容缓冲区
    buffer = []
    # 初始化当前标题路径
    current_path = ""
    # 遍历所有文本行
    for text, size in all_lines:
        # 若字号明显大于正文字号且文本较短，判定为标题
        if size > body_size + 1.5 and len(text) <= 40:
            # 若缓冲区有内容，先保存上一章节
            if buffer:
                # 添加上一章节
                sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
                # 清空缓冲区
                buffer = []
            # 根据字号差推断标题层级，最多 3 级
            level = min(3, max(1, int(size - body_size)))
            # 弹出层级大于等于当前的标题
            while heading_stack and heading_stack[-1][0] >= level:
                # 弹出栈顶标题
                heading_stack.pop()
            # 当前标题入栈
            heading_stack.append((level, text))
            # 拼出标题路径
            current_path = " > ".join(item[1] for item in heading_stack)
        # 否则视为正文
        else:
            # 加入内容缓冲区
            buffer.append(text)
    # 保存最后一个章节
    if buffer:
        # 添加最后一个章节
        sections.append(Section(title_path=current_path, content="\n".join(buffer).strip()))
    # 返回章节列表
    return sections

# 解析纯文本，整篇作为一个无标题章节
def parse_txt(path):
    # 读取文件内容，兼容 UTF-8 和 GBK 编码
    text = read_text_file(path)
    # 返回一个无标题路径的章节
    return [Section(title_path="", content=text.strip())]

# 解析 Excel 文档，按行拼接成文本
def parse_xlsx(path):
    # 打开 Excel 工作簿，只读模式
    workbook = load_workbook(str(path), read_only=True, data_only=True)
    # 初始化章节列表
    sections = []
    # 遍历所有工作表
    for sheet in workbook.worksheets:
        # 初始化当前工作表的行文本列表
        rows = []
        # 逐行读取工作表
        for row in sheet.iter_rows(values_only=True):
            # 将非空单元格转为字符串并用制表符拼接
            line = "\t".join("" if cell is None else str(cell) for cell in row)
            # 若拼接后为空行则跳过
            if line.strip():
                # 加入行文本列表
                rows.append(line)
        # 若该工作表有内容，添加为章节
        if rows:
            # 以工作表名称作为标题路径
            sections.append(Section(title_path=sheet.title, content="\n".join(rows)))
    # 关闭工作簿
    workbook.close()
    # 返回章节列表
    return sections

# 解析 CSV 文档，按行拼接成文本
def parse_csv(path):
    # 以 UTF-8 BOM 编码打开文件
    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        # 读取全部内容
        content = file.read()
    # 用 sniff 自动检测分隔符，失败则默认逗号
    try:
        # 检测 CSV 分隔符
        dialect = csv.Sniffer().sniff(content[:1024])
    # 若检测失败
    except csv.Error:
        # 使用默认逗号分隔符
        dialect = csv.excel
    # 使用检测到的分隔符解析 CSV
    reader = csv.reader(io.StringIO(content), dialect)
    # 初始化行文本列表
    rows = []
    # 逐行读取
    for row in reader:
        # 将单元格用制表符拼接
        line = "\t".join(cell.strip() for cell in row)
        # 若非空则加入列表
        if line.strip():
            # 加入行文本列表
            rows.append(line)
    # 返回单个无标题章节
    return [Section(title_path="", content="\n".join(rows))]

# 读取文本文件，先尝试 UTF-8，失败后回退 GBK
def read_text_file(path):
    # 尝试用 UTF-8 编码读取
    try:
        # 以 UTF-8 打开文件
        with open(path, "r", encoding="utf-8") as file:
            # 返回文件内容
            return file.read()
    # 若 UTF-8 解码失败
    except UnicodeDecodeError:
        # 用 GBK 编码重新读取
        with open(path, "r", encoding="gbk") as file:
            # 返回文件内容
            return file.read()
