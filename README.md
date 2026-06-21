# gsb-0026 本地图片 EXIF 整理与重命名工具

使用 Python CLI 实现的图片整理工具。用户指定图片目录后，程序读取 JPG/PNG 文件的拍摄时间或文件修改时间，按日期生成目录，并按规则重命名图片。

## 功能特性

- **EXIF 时间读取**：优先读取 JPEG 文件的 EXIF 拍摄时间（DateTimeOriginal）
- **文件时间回退**：无 EXIF 信息时（如 PNG 文件），自动使用文件修改时间
- **日期目录分类**：按拍摄日期自动创建目录（格式可自定义）
- **智能重命名**：按时间戳+序号规则重命名，保持时间顺序
- **预览模式 (dry-run)**：先预览整理效果，不实际移动文件
- **冲突处理**：重名文件自动添加序号后缀
- **复制/移动模式**：支持复制（保留原文件）或移动模式
- **操作日志**：完整记录所有操作
- **撤销清单**：生成 JSON 格式的撤销清单，可一键回滚
- **零外部依赖**：仅使用 Python 标准库，无需安装 Pillow 等第三方库

## 文件说明

| 文件 | 说明 |
|------|------|
| `photo_organizer.py` | 主程序，图片整理工具 |
| `generate_samples.py` | 示例图片生成脚本 |
| `test_organizer.py` | 验证测试脚本 |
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

### 3. 实际整理图片

```bash
python photo_organizer.py sample_photos
```

整理后，图片将按日期分类到不同目录，并重命名。

### 4. 整理到指定输出目录

```bash
python photo_organizer.py sample_photos -o ./organized_photos
```

### 5. 复制模式（保留原文件）

```bash
python photo_organizer.py sample_photos -o ./organized_photos --copy
```

### 6. 自定义日期目录格式

```bash
python photo_organizer.py sample_photos --date-format "%Y/%m/%d"
```

这将创建 `年/月/日` 三级目录结构。

### 7. 撤销操作

整理完成后会自动生成 `undo_YYYYMMDD_HHMMSS.json` 撤销清单文件。

```bash
python photo_organizer.py --undo undo_20240101_120000.json
```

### 8. 保存操作日志

```bash
python photo_organizer.py sample_photos --log-file organize.log
```

## 命令行参数

```
usage: photo_organizer.py [-h] [-o OUTPUT] [--dry-run] [--copy]
                          [--date-format DATE_FORMAT] [--undo UNDO]
                          [--log-file LOG_FILE] [--undo-file UNDO_FILE]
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

示例:
  photo_organizer.py ./photos                      # 整理当前目录下的 photos 文件夹
  photo_organizer.py ./photos --dry-run            # 预览整理效果
  photo_organizer.py ./photos -o ./organized       # 整理到指定输出目录
  photo_organizer.py ./photos --copy               # 复制模式（不移动原文件）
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
- **无外部依赖**：仅使用 Python 标准库（`os`, `shutil`, `struct`, `json`, `logging`, `argparse`, `datetime`）
- **递归扫描**：使用 `os.walk` 递归遍历子目录中的所有图片
- **冲突处理**：自动检测目标文件是否存在，添加序号后缀避免覆盖

对应题目见 ./题目.md。
