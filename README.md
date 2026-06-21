# gsb-0026 本地图片 EXIF 整理与重命名工具

使用 Python CLI 实现的图片整理工具。用户指定图片目录后，程序读取 JPG/PNG 文件的拍摄时间或文件修改时间，按日期生成目录，并按规则重命名图片。

## 功能特性

- **EXIF 时间读取**：优先读取 JPEG 文件的 EXIF 拍摄时间（DateTimeOriginal）
- **文件时间回退**：无 EXIF 信息时（如 PNG 文件），自动使用文件修改时间
- **损坏文件跳过**：自动检测损坏的 JPEG 文件（无效文件头），跳过并记录，不中断整体整理
- **扫描报告**：整理前输出图片总数、按扩展名统计、EXIF/mtime 时间来源统计、预计日期目录数和潜在冲突数
- **报告导出**：通过 `--report-file` 将扫描报告导出为 JSON，包含每张图片的源路径、时间来源、目标目录、目标文件名和冲突标记
- **日期目录分类**：按拍摄日期自动创建目录（格式可自定义）
- **智能重命名**：按时间戳+序号规则重命名，保持时间顺序
- **预览模式 (dry-run)**：先预览整理效果，不实际移动文件
- **冲突处理**：重名文件自动添加序号后缀
- **复制/移动模式**：支持复制（保留原文件）或移动模式
- **操作日志**：完整记录所有操作，多次调用不重复输出
- **撤销清单**：生成 JSON 格式的撤销清单，可一键回滚
- **零外部依赖**：仅使用 Python 标准库，无需安装 Pillow 等第三方库

## 文件说明

| 文件 | 说明 |
|------|------|
| `photo_organizer.py` | 主程序，图片整理工具 |
| `generate_samples.py` | 示例图片生成脚本 |
| `test_organizer.py` | 验证测试脚本 |
| `.gitignore` | Git 忽略规则，排除运行产物 |
| `sample_photos/` | 示例图片目录（运行生成脚本后创建） |

## 快速开始

### 1. 生成示例图片

```bash
python generate_samples.py
```

这将在 `sample_photos/` 目录下生成 11 个测试图片，包括：
- 5 张带 EXIF 拍摄时间的 JPEG 图片
- 3 张 PNG 图片（使用文件修改时间）
- 3 张用于测试重名冲突的图片（相同 EXIF 时间）

### 2. 预览整理效果（dry-run）

```bash
python photo_organizer.py sample_photos --dry-run
```

输出将显示每个文件的源路径和目标路径，但不会实际移动文件。

### 3. 扫描报告

```bash
python photo_organizer.py sample_photos --report-file report.json
```

整理前自动扫描并输出报告摘要，同时将完整报告导出为 JSON 文件。报告内容包括：
- 图片总数与按扩展名统计
- EXIF 时间可读取数量与文件修改时间回退数量
- 预计生成的日期目录数量
- 潜在重名冲突数量
- 每个图片的源路径、时间来源（`exif`/`mtime`/`error`）、目标目录、目标文件名和是否存在冲突

### 4. 实际整理图片

```bash
python photo_organizer.py sample_photos
```

整理后，图片将按日期分类到不同目录，并重命名。

### 5. 整理到指定输出目录

```bash
python photo_organizer.py sample_photos -o ./organized_photos
```

### 6. 复制模式（保留原文件）

```bash
python photo_organizer.py sample_photos -o ./organized_photos --copy
```

### 7. 自定义日期目录格式

```bash
python photo_organizer.py sample_photos --date-format "%Y/%m/%d"
```

这将创建 `年/月/日` 三级目录结构。

### 8. 撤销操作

整理完成后会自动生成 `undo_YYYYMMDD_HHMMSS.json` 撤销清单文件。

```bash
python photo_organizer.py --undo undo_20240101_120000.json
```

### 9. 保存操作日志

```bash
python photo_organizer.py sample_photos --log-file organize.log
```

## 命令行参数

```
usage: photo_organizer.py [-h] [-o OUTPUT] [--dry-run] [--copy]
                          [--date-format DATE_FORMAT] [--undo UNDO]
                          [--log-file LOG_FILE] [--undo-file UNDO_FILE]
                          [--report-file REPORT_FILE]
                          [source]

本地图片 EXIF 整理与重命名工具

positional arguments:
  source                源图片目录

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        输出目录（默认与源目录相同）
  --dry-run             预览模式，不实际移动文件
  --copy                复制模式（保留原文件）
  --date-format DATE_FORMAT
                        日期目录格式（默认: %Y-%m-%d）
  --undo UNDO           从指定的撤销清单文件执行撤销操作
  --log-file LOG_FILE   日志文件路径
  --undo-file UNDO_FILE
                        自定义撤销清单输出路径
  --report-file REPORT_FILE
                        扫描报告导出为 JSON 文件

示例:
  photo_organizer.py ./photos                      # 整理当前目录下的 photos 文件夹
  photo_organizer.py ./photos --dry-run            # 预览整理效果
  photo_organizer.py ./photos -o ./organized       # 整理到指定输出目录
  photo_organizer.py ./photos --copy               # 复制模式（不移动原文件）
  photo_organizer.py ./photos --report-file report.json  # 导出扫描报告
  photo_organizer.py --undo undo_20240101.json     # 执行撤销操作
```

## 重命名规则

文件命名格式：`YYYYMMDD_HHMMSS_NNNN.ext`

- `YYYYMMDD`：拍摄日期（年月日）
- `HHMMSS`：拍摄时间（时分秒）
- `NNNN`：当日序号（4 位数字，从 0001 开始）
- `ext`：文件扩展名（小写）

示例：`20240115_103000_0001.jpg`

## 目录结构

整理前：
```
sample_photos/
├── photo_001.jpg
├── photo_002.jpg
├── screenshot_001.png
├── vacation/
│   ├── trip_001.jpeg
│   └── trip_002.jpeg
└── conflict_test/
    ├── conflict_img_1.jpg
    └── conflict_img_2.jpg
```

整理后：
```
sample_photos/
├── 2024-01-15/
│   ├── 20240115_103000_0001.jpg
│   ├── 20240115_110000_0002.png
│   └── 20240115_144530_0003.jpg
├── 2024-02-20/
│   ├── 20240220_090000_0001.jpeg
│   └── 20240220_103000_0002.png
└── 2024-03-10/
    └── 20240310_154500_0001.png
```

## 异常文件处理策略

整理过程中遇到异常文件时，工具不会中断整体整理，而是跳过并记录：

| 异常类型 | 判断依据 | 处理方式 |
|----------|----------|----------|
| 损坏 JPEG | `.jpg`/`.jpeg` 文件不以 `\xff\xd8` 开头 | 跳过，记录到日志和报告 |
| 空文件 | 文件长度为 0，无法通过 JPEG 文件头校验 | 跳过，记录到日志和报告 |
| 非 JPEG 伪扩展名 | 文件内容与 `.jpg` 扩展名不匹配 | 跳过，记录到日志和报告 |
| 无法读取时间 | 文件系统错误导致无法获取修改时间 | 跳过，记录到日志和报告 |

整理结果中包含 `skipped`（跳过数量）和 `skipped_files`（跳过文件详情列表）。扫描报告中同样统计 `skipped_count`。

## .gitignore 说明

项目已配置 `.gitignore`，排除以下运行产物：

| 排除项 | 说明 |
|--------|------|
| `__pycache__/` | Python 编译缓存 |
| `*.pyc`, `*.pyo` | 编译字节码 |
| `*.log` | 日志文件 |
| `undo_*.json` | 撤销清单文件 |
| `sample_photos/` | 示例图片目录 |
| `organized_photos/` | 整理输出目录 |
| `.DS_Store`, `Thumbs.db`, `desktop.ini` | 系统隐藏文件 |
| `*.tmp`, `*.bak`, `*.swp` | 临时和备份文件 |

## 运行产物

运行工具后可能产生以下文件：

| 产物 | 说明 | 是否被 Git 忽略 |
|------|------|------------------|
| `undo_YYYYMMDD_HHMMSS.json` | 撤销清单 | ✅ |
| `*.log` | 操作日志 | ✅ |
| `report.json` | 扫描报告（使用 `--report-file` 时） | ❌ 自定义路径 |
| `sample_photos/` | 示例图片 | ✅ |
| 日期目录（如 `2024-01-15/`） | 整理结果目录 | 视输出位置 |

## 运行验证测试

```bash
python test_organizer.py
```

测试覆盖以下场景：
1. 获取图片文件列表
2. 读取 JPEG EXIF 时间
3. PNG 文件回退到文件修改时间
4. 预览模式 (dry-run)
5. 实际整理（移动模式）
6. 重名冲突处理
7. 复制模式
8. 撤销清单生成
9. 执行撤销操作
10. 自定义日期目录格式
11. 输出到指定目录
12. .gitignore 检查
13. 扫描报告功能
14. 扫描报告导出为 JSON
15. 损坏图片跳过处理
16. 日志不重复输出
17. EXIF 与文件修改时间统计
18. 扫描报告冲突检测

## 撤销清单格式

撤销清单为 JSON 格式，包含所有操作的逆向映射：

```json
{
  "timestamp": "2024-01-01 12:00:00",
  "source_dir": "/path/to/source",
  "target_dir": "/path/to/target",
  "operations": [
    {
      "from": "/path/to/target/2024-01-15/20240115_103000_0001.jpg",
      "to": "/path/to/source/photo_001.jpg",
      "is_copy": false
    }
  ]
}
```

## 技术实现

- **EXIF 解析**：使用 `struct` 模块手动解析 JPEG 文件中的 TIFF/EXIF 结构
- **损坏检测**：通过 JPEG 文件头（`\xff\xd8`）校验判断文件是否损坏
- **日志防重复**：`setup_logging` 检测已有 handler，避免多次调用时重复添加
- **异常容错**：整理过程中对每个文件独立 try/except，异常文件跳过而不中断
- **无外部依赖**：仅使用 Python 标准库（`os`, `shutil`, `struct`, `json`, `logging`, `argparse`, `datetime`）
- **递归扫描**：使用 `os.walk` 递归遍历子目录中的所有图片
- **冲突处理**：自动检测目标文件是否存在，添加序号后缀避免覆盖

对应题目见 ./题目.md。
